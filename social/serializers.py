from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db.models import Q
from users.serializers import UserPublicSerializer
from .models import Friendship, ChatMessage, BlockedUser, Report, BannedUser

User = get_user_model()


class FriendshipSerializer(serializers.ModelSerializer):
    requester = UserPublicSerializer(read_only=True)
    receiver = UserPublicSerializer(read_only=True)
    
    class Meta:
        model = Friendship
        fields = ['id', 'requester', 'receiver', 'status', 'created_at', 'updated_at']
        read_only_fields = ['requester', 'status', 'created_at', 'updated_at']


class ChatMessageSerializer(serializers.ModelSerializer):
    sender = UserPublicSerializer(read_only=True)
    receiver = UserPublicSerializer(read_only=True)
    
    class Meta:
        model = ChatMessage
        fields = ['id', 'sender', 'receiver', 'message', 'is_read', 'created_at']
        read_only_fields = ['sender', 'is_read', 'created_at']


class ChatMessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['receiver', 'message']
    
    def validate_receiver(self, value):
        # Check if users are friends
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            # Check if user is blocked
            from .models import BlockedUser
            is_blocked = BlockedUser.objects.filter(
                (Q(blocker=request.user) & Q(blocked=value)) |
                (Q(blocker=value) & Q(blocked=request.user))
            ).exists()
            
            if is_blocked:
                raise serializers.ValidationError("You cannot message this user. One of you has blocked the other.")
            
            friendship = Friendship.objects.filter(
                status='accepted',
            ).filter(
                (Q(requester=request.user) & Q(receiver=value)) |
                (Q(requester=value) & Q(receiver=request.user))
            ).exists()
            
            if not friendship and request.user != value:
                raise serializers.ValidationError("You can only message your friends")
        
        return value


class BlockedUserSerializer(serializers.ModelSerializer):
    blocked_user_info = UserPublicSerializer(source='blocked', read_only=True)
    
    class Meta:
        model = BlockedUser
        fields = ['id', 'blocked_user_info', 'created_at', 'reason']
        read_only_fields = ['created_at']


class ReportSerializer(serializers.ModelSerializer):
    reporter_info = UserPublicSerializer(source='reporter', read_only=True)
    reported_user_info = UserPublicSerializer(source='reported_user', read_only=True)
    
    class Meta:
        model = Report
        fields = [
            'id', 'reporter_info', 'reported_user_info', 'report_type', 
            'description', 'status', 'admin_notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['reporter_info', 'reported_user_info', 'status', 'admin_notes', 'created_at', 'updated_at']


class ReportListSerializer(serializers.ModelSerializer):
    reporter_username = serializers.CharField(source='reporter.username', read_only=True)
    reported_user_username = serializers.CharField(source='reported_user.username', read_only=True)
    reported_user_id = serializers.IntegerField(source='reported_user.id', read_only=True)
    reporter_id = serializers.IntegerField(source='reporter.id', read_only=True)
    report_count = serializers.SerializerMethodField()
    description = serializers.CharField(read_only=True)
    admin_notes = serializers.CharField(read_only=True)
    
    class Meta:
        model = Report
        fields = [
            'id', 'reporter_username', 'reported_user_username', 'reported_user_id', 'reporter_id',
            'report_type', 'description', 'status', 'admin_notes', 'created_at', 'report_count'
        ]
    
    def get_report_count(self, obj):
        return Report.objects.filter(reported_user=obj.reported_user).count()


class BannedUserSerializer(serializers.ModelSerializer):
    user_info = UserPublicSerializer(source='user', read_only=True)
    banned_by_username = serializers.CharField(source='banned_by.username', read_only=True)
    
    class Meta:
        model = BannedUser
        fields = ['id', 'user_info', 'banned_by_username', 'reason', 'permanent', 'banned_until', 'created_at']
        read_only_fields = ['created_at']


