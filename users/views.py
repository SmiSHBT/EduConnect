from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.db.models import Q
from django.utils import timezone
from core.permissions import IsAdmin, IsAdminRole
from .models import User
from .serializers import UserSerializer, UserRegistrationSerializer, UserPublicSerializer


class RegisterView(generics.CreateAPIView):
    """User registration endpoint"""
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'user': UserSerializer(user).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login_view(request):
    """User login endpoint"""
    username = request.data.get('username')
    password = request.data.get('password')
    
    if not username or not password:
        return Response(
            {'error': 'Username and password are required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    user = authenticate(username=username, password=password)
    
    if user is None:
        return Response(
            {'error': 'Invalid credentials'},
            status=status.HTTP_401_UNAUTHORIZED
        )
    
    # Check if user is banned
    if user.is_banned:
        return Response(
            {'error': 'Your account has been banned. Please contact administrators for more information.'},
            status=status.HTTP_403_FORBIDDEN
        )
    
    refresh = RefreshToken.for_user(user)
    
    return Response({
        'user': UserSerializer(user).data,
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    })


class UserProfileView(generics.RetrieveUpdateAPIView):
    """Get and update current user profile"""
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_object(self):
        return self.request.user
    
    def update(self, request, *args, **kwargs):
        # Handle partial updates (PATCH)
        partial = kwargs.pop('partial', True)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)


class UserPublicProfileView(generics.RetrieveAPIView):
    """Get public user profile (restricted: friends or admins)"""
    queryset = User.objects.all()
    serializer_class = UserPublicSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'id'

    def get_object(self):
        obj = super().get_object()
        # allow if requesting own profile
        if self.request.user == obj:
            return obj
        # allow if admin (check both role and is_staff)
        if self.request.user.is_staff or self.request.user.role == 'admin':
            return obj
        # allow only if friendship accepted
        from social.models import Friendship
        exists = Friendship.objects.filter(
            status='accepted'
        ).filter(
            (Q(requester=self.request.user) & Q(receiver=obj)) |
            (Q(requester=obj) & Q(receiver=self.request.user))
        ).exists()
        if not exists:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('You can only view profiles of your friends')
        return obj


class UserListView(generics.ListAPIView):
    """List users with filtering"""
    queryset = User.objects.filter(role='student')
    serializer_class = UserPublicSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        main_interest = self.request.query_params.get('main_interest', None)
        if main_interest:
            queryset = queryset.filter(main_interest=main_interest)
        return queryset.order_by('-points', '-current_streak')


@api_view(['GET'])
@permission_classes([IsAdmin])
def admin_user_search(request):
    q = request.query_params.get('q', '').strip()
    if not q:
        return Response({'results': []})
    users = User.objects.filter(
        Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
    ).order_by('-points')[:50]
    serializer = UserPublicSerializer(users, many=True)
    return Response({'results': serializer.data})


@api_view(['POST'])
@permission_classes([IsAdmin])
def admin_set_points(request, user_id):
    try:
        u = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

    data = request.data
    if 'points' in data:
        try:
            pts = int(data.get('points'))
            u.points = pts
            u.save()
            return Response({'message': 'Points set', 'user': UserPublicSerializer(u).data})
        except Exception:
            return Response({'error': 'Invalid points value'}, status=status.HTTP_400_BAD_REQUEST)

    if 'delta' in data:
        try:
            delta = int(data.get('delta'))
            u.points += delta
            u.save()
            return Response({'message': 'Points updated', 'user': UserPublicSerializer(u).data})
        except Exception:
            return Response({'error': 'Invalid delta value'}, status=status.HTTP_400_BAD_REQUEST)

    return Response({'error': 'No action specified'}, status=status.HTTP_400_BAD_REQUEST)


class UserListView(generics.ListAPIView):
    """List all users with their statistics"""
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]

    def get_queryset(self):
        """Return all users except superusers"""
        return User.objects.filter(is_staff=False).order_by('-date_joined')


@api_view(['GET'])
@permission_classes([IsAdmin])
def user_stats(request):
    """Get overall user statistics for admin dashboard"""
    from django.db.models import Count, Sum, Q
    from achievements.models import UserAchievement
    from events.models import EventParticipant, Event
    from courses.models import Lesson, Task
    from datetime import timedelta
    
    # User statistics
    total_users = User.objects.filter(is_staff=False).count()
    banned_users = User.objects.filter(is_banned=True).count()
    
    # Active users (users with activity in last 30 days)
    thirty_days_ago = timezone.now() - timedelta(days=30)
    active_users = User.objects.filter(
        is_staff=False,
        last_login__gte=thirty_days_ago
    ).count()
    
    # Overall statistics
    total_achievements = UserAchievement.objects.count()
    total_event_participations = EventParticipant.objects.count()
    total_events = Event.objects.count()
    
    # Courses/Lessons stats
    total_lessons = Lesson.objects.count()
    total_tasks = Task.objects.count()
    
    # Points distributed
    total_points_earned = User.objects.filter(is_staff=False).aggregate(
        total=Sum('points')
    )['total'] or 0
    
    return Response({
        'total_users': total_users,
        'banned_users': banned_users,
        'active_users': active_users,
        'total_achievements': total_achievements,
        'total_events': total_events,
        'total_event_participations': total_event_participations,
        'total_lessons': total_lessons,
        'total_tasks': total_tasks,
        'total_points_earned': total_points_earned,
        'timestamp': timezone.now()
    })