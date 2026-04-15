from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db.models import Q
from django.contrib.auth import get_user_model
from core.permissions import IsAdminRole
from .models import Friendship, ChatMessage, BlockedUser, Report, BannedUser
from .serializers import UserPublicSerializer
from .serializers import (
    FriendshipSerializer, ChatMessageSerializer, ChatMessageCreateSerializer,
    BlockedUserSerializer, ReportSerializer, ReportListSerializer, BannedUserSerializer
)
import requests
import os
import logging

User = get_user_model()
logger = logging.getLogger(__name__)



@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_friend_request(request, user_id):
    """Send a friend request"""
    try:
        receiver = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    if receiver == request.user:
        return Response(
            {'error': 'Cannot send friend request to yourself'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Check if friendship already exists
    friendship = Friendship.objects.filter(
        (Q(requester=request.user) & Q(receiver=receiver)) |
        (Q(requester=receiver) & Q(receiver=request.user))
    ).first()
    
    if friendship:
        if friendship.status == 'accepted':
            return Response({'error': 'Already friends'}, status=status.HTTP_400_BAD_REQUEST)
        elif friendship.status == 'pending':
            if friendship.requester == request.user:
                return Response({'error': 'Friend request already sent'}, status=status.HTTP_400_BAD_REQUEST)
            else:
                # Accept existing request
                friendship.status = 'accepted'
                friendship.save()
                return Response({
                    'message': 'Friend request accepted',
                    'friendship': FriendshipSerializer(friendship).data
                })
    
    # Create new friend request
    friendship = Friendship.objects.create(
        requester=request.user,
        receiver=receiver,
        status='pending'
    )
    
    return Response({
        'message': 'Friend request sent',
        'friendship': FriendshipSerializer(friendship).data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def respond_friend_request(request, friendship_id):
    """Accept or reject a friend request"""
    action = request.data.get('action')  # 'accept' or 'reject'
    
    if action not in ['accept', 'reject']:
        return Response(
            {'error': 'Invalid action. Use "accept" or "reject"'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        friendship = Friendship.objects.get(
            id=friendship_id,
            receiver=request.user,
            status='pending'
        )
    except Friendship.DoesNotExist:
        return Response({'error': 'Friend request not found'}, status=status.HTTP_404_NOT_FOUND)
    
    if action == 'accept':
        friendship.status = 'accepted'
    else:
        friendship.status = 'rejected'
    
    friendship.save()

    # notify requester about accept/reject via realtime server
    try:
        import requests, os
        REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
        if action == 'accept':
            msg = f"{request.user.username} accepted your friend request"
            ntype = 'friend_accept'
        else:
            msg = f"{request.user.username} rejected your friend request"
            ntype = 'friend_reject'
        requests.post(f"{REALTIME_URL}/api/notifications/send", json={
            'userId': friendship.requester.id,
            'type': ntype,
            'message': msg,
            'data': {'friendship_id': friendship.id, 'user_id': request.user.id}
        }, timeout=3)
    except Exception:
        pass
    
    return Response({
        'message': f'Friend request {action}ed',
        'friendship': FriendshipSerializer(friendship).data
    })


@api_view(['DELETE'])
@permission_classes([permissions.IsAuthenticated])
def remove_friend(request, friendship_id):
    """Remove a friend"""
    try:
        friendship = Friendship.objects.get(
            id=friendship_id,
            status='accepted'
        )
    except Friendship.DoesNotExist:
        return Response({'error': 'Friendship not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Check if user is part of this friendship
    if friendship.requester != request.user and friendship.receiver != request.user:
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)
    
    friendship.delete()
    
    return Response({'message': 'Friend removed'})


@api_view(['DELETE'])
@permission_classes([permissions.IsAuthenticated])
def remove_friend_by_user(request, user_id):
    """Remove a friend by user ID"""
    try:
        friend_user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    try:
        friendship = Friendship.objects.filter(
            status='accepted'
        ).filter(
            (Q(requester=request.user) & Q(receiver=friend_user)) |
            (Q(requester=friend_user) & Q(receiver=request.user))
        ).first()
        
        if not friendship:
            return Response({'error': 'Friendship not found'}, status=status.HTTP_404_NOT_FOUND)
        
        friendship.delete()
        return Response({'message': 'Friend removed'})
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class FriendListView(generics.ListAPIView):
    """List user's friends"""
    serializer_class = UserPublicSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        friendships = Friendship.objects.filter(
            status='accepted'
        ).filter(
            Q(requester=self.request.user) | Q(receiver=self.request.user)
        )
        
        friend_ids = []
        for friendship in friendships:
            if friendship.requester == self.request.user:
                friend_ids.append(friendship.receiver.id)
            else:
                friend_ids.append(friendship.requester.id)
        
        return User.objects.filter(id__in=friend_ids)


class FriendRequestListView(generics.ListAPIView):
    """List pending friend requests"""
    serializer_class = FriendshipSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Friendship.objects.filter(
            receiver=self.request.user,
            status='pending'
        )


class ChatMessageListView(generics.ListAPIView):
    """List chat messages with a specific user"""
    serializer_class = ChatMessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        other_user_id = self.request.query_params.get('user_id')
        if not other_user_id:
            return ChatMessage.objects.none()
        
        return ChatMessage.objects.filter(
            (Q(sender=self.request.user) & Q(receiver_id=other_user_id)) |
            (Q(sender_id=other_user_id) & Q(receiver=self.request.user))
        ).order_by('created_at')


class UserSearchView(generics.ListAPIView):
    """Search for users by username, name or interest"""
    serializer_class = UserPublicSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        q = self.request.query_params.get('q', '').strip()
        if not q:
            return User.objects.none()

        return User.objects.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(main_interest__icontains=q)
        ).exclude(id=self.request.user.id)[:50]


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_message(request):
    """Send a chat message"""
    # Check if users are blocked before validation
    receiver_id = request.data.get('receiver')
    if receiver_id:
        try:
            receiver = User.objects.get(id=receiver_id)
            is_blocked = BlockedUser.objects.filter(
                (Q(blocker=request.user) & Q(blocked=receiver)) |
                (Q(blocker=receiver) & Q(blocked=request.user))
            ).exists()
            if is_blocked:
                return Response(
                    {'error': 'You cannot message this user. One of you has blocked the other.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except User.DoesNotExist:
            pass
    
    serializer = ChatMessageCreateSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)
    
    message = ChatMessage.objects.create(
        sender=request.user,
        receiver=serializer.validated_data['receiver'],
        message=serializer.validated_data['message']
    )
    
    message_data = ChatMessageSerializer(message).data
    
    # FIX #11: After creating message via REST, emit it to Socket.IO so the receiver gets real-time notification
    # even if they're not connected via socket at this moment
    try:
        REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
        receiver_id = serializer.validated_data['receiver'].id
        
        # Prepare message payload in the same format as Socket.IO messages
        socket_message_payload = {
            'id': message.id,
            'sender': message.sender.id,
            'sender_id': message.sender.id,
            'sender_username': message.sender.username,
            'receiver': message.receiver.id,
            'receiver_id': message.receiver.id,
            'message': message.message,
            'is_read': message.is_read,
            'created_at': message.created_at.isoformat() if hasattr(message.created_at, 'isoformat') else str(message.created_at)
        }
        
        # POST to realtime server's notification endpoint
        # The server will use Socket.IO to broadcast this to the receiver
        response = requests.post(
            f'{REALTIME_URL}/api/notifications/send',
            json={
                'userId': receiver_id,
                'type': 'receive_message',
                'message': 'New message',
                'data': socket_message_payload
            },
            timeout=5
        )
        
        if response.status_code == 200:
            logger.info(f'[send_message] REST: Message {message.id} sent via Socket.IO to user {receiver_id}')
        else:
            logger.warning(f'[send_message] REST: Failed to emit message {message.id} to Socket.IO (status={response.status_code})')
    except requests.exceptions.RequestException as e:
        # Don't fail the REST response if Socket.IO emission fails
        # The message is already saved in the database
        logger.warning(f'[send_message] REST: Could not connect to realtime server ({REALTIME_URL}): {str(e)}')
    except Exception as e:
        logger.error(f'[send_message] REST: Error emitting to Socket.IO: {str(e)}')
    
    return Response({
        'message': 'Message sent',
        'chat_message': message_data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mark_messages_read(request, user_id):
    """Mark messages from a user as read"""
    ChatMessage.objects.filter(
        sender_id=user_id,
        receiver=request.user,
        is_read=False
    ).update(is_read=True)
    
    return Response({'message': 'Messages marked as read'})


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def block_user(request, user_id):
    """Block a user"""
    try:
        user_to_block = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    if user_to_block == request.user:
        return Response({'error': 'Cannot block yourself'}, status=status.HTTP_400_BAD_REQUEST)
    
    blocked, created = BlockedUser.objects.get_or_create(
        blocker=request.user,
        blocked=user_to_block,
        defaults={'reason': request.data.get('reason', '')}
    )
    
    if not created:
        return Response({'error': 'User already blocked'}, status=status.HTTP_400_BAD_REQUEST)
    
    return Response({
        'message': 'User blocked successfully',
        'blocked_user': BlockedUserSerializer(blocked).data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def unblock_user(request, user_id):
    """Unblock a user"""
    try:
        blocked = BlockedUser.objects.get(blocker=request.user, blocked_id=user_id)
        blocked.delete()
        return Response({'message': 'User unblocked successfully'}, status=status.HTTP_200_OK)
    except BlockedUser.DoesNotExist:
        # Check if user exists
        try:
            User.objects.get(id=user_id)
            # User exists but is not blocked - this is not an error, return success
            return Response({'message': 'User is not blocked'}, status=status.HTTP_200_OK)
        except User.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)


class BlockedUsersListView(generics.ListAPIView):
    """List blocked users"""
    serializer_class = BlockedUserSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return BlockedUser.objects.filter(blocker=self.request.user).order_by('-created_at')


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def report_user(request, user_id):
    """Report a user"""
    try:
        reported_user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    if reported_user == request.user:
        return Response({'error': 'Cannot report yourself'}, status=status.HTTP_400_BAD_REQUEST)
    
    report_type = request.data.get('report_type')
    description = request.data.get('description')
    
    if not report_type or not description:
        return Response(
            {'error': 'report_type and description are required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Create or update report
    report, created = Report.objects.get_or_create(
        reporter=request.user,
        reported_user=reported_user,
        report_type=report_type,
        defaults={'description': description}
    )
    
    if not created:
        report.description = description
        report.save()
    
    return Response({
        'message': 'User reported successfully',
        'report': ReportSerializer(report).data
    }, status=status.HTTP_201_CREATED)


class ReportsListView(generics.ListAPIView):
    """List all reports (admin only)"""
    serializer_class = ReportListSerializer
    permission_classes = [IsAdminRole]
    
    def get_queryset(self):
        status_filter = self.request.query_params.get('status')
        queryset = Report.objects.select_related('reporter', 'reported_user').order_by('-created_at')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset


@api_view(['PATCH'])
@permission_classes([IsAdminRole])
def update_report_status(request, report_id):
    """Update report status (admin only)"""
    try:
        report = Report.objects.get(id=report_id)
    except Report.DoesNotExist:
        return Response({'error': 'Report not found'}, status=status.HTTP_404_NOT_FOUND)
    
    new_status = request.data.get('status')
    admin_notes = request.data.get('admin_notes', '')
    
    if new_status:
        report.status = new_status
    if admin_notes:
        report.admin_notes = admin_notes
    
    report.save()
    
    return Response({
        'message': 'Report updated',
        'report': ReportSerializer(report).data
    })


@api_view(['POST'])
@permission_classes([IsAdminRole])
def ban_user(request, user_id):
    """Ban a user (admin only)"""
    try:
        user_to_ban = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    if user_to_ban.is_staff or user_to_ban.is_superuser:
        return Response({'error': 'Cannot ban admin users'}, status=status.HTTP_403_FORBIDDEN)
    
    reason = request.data.get('reason', 'No reason provided')
    permanent = request.data.get('permanent', True)
    banned_until = request.data.get('banned_until', None)
    
    # Mark user as banned
    user_to_ban.is_banned = True
    user_to_ban.save()
    
    # Create ban record
    ban_record, created = BannedUser.objects.get_or_create(
        user=user_to_ban,
        defaults={
            'banned_by': request.user,
            'reason': reason,
            'permanent': permanent,
            'banned_until': banned_until
        }
    )
    
    # Update report status if linked
    reports = Report.objects.filter(reported_user=user_to_ban, status='pending')
    reports.update(status='banned')
    
    return Response({
        'message': 'User banned successfully',
        'ban_record': BannedUserSerializer(ban_record).data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([IsAdminRole])
def unban_user(request, user_id):
    """Unban a user (admin only)"""
    try:
        user_to_unban = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    user_to_unban.is_banned = False
    user_to_unban.save()
    
    BannedUser.objects.filter(user=user_to_unban).delete()
    
    return Response({'message': 'User unbanned successfully'})


class BannedUsersListView(generics.ListAPIView):
    """List banned users (admin only)"""
    serializer_class = BannedUserSerializer
    permission_classes = [IsAdminRole]
    queryset = BannedUser.objects.all().order_by('-created_at')
