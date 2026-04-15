from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from .models import Achievement, UserAchievement
from .serializers import AchievementSerializer, UserAchievementSerializer
from core.permissions import IsAdmin

User = get_user_model()


class AchievementListView(generics.ListAPIView):
    """List all active achievements"""
    queryset = Achievement.objects.filter(is_active=True)
    serializer_class = AchievementSerializer
    permission_classes = [permissions.AllowAny]


class AchievementDetailView(generics.RetrieveAPIView):
    """Get achievement details"""
    queryset = Achievement.objects.filter(is_active=True)
    serializer_class = AchievementSerializer
    permission_classes = [permissions.AllowAny]


class UserAchievementsView(generics.ListAPIView):
    """Get user's achievements"""
    serializer_class = UserAchievementSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user_id = self.request.query_params.get('user_id')
        if user_id:
            return UserAchievement.objects.filter(user_id=user_id).select_related('achievement')
        return UserAchievement.objects.filter(
            user=self.request.user
        ).select_related('achievement').order_by('-earned_at')


@api_view(['POST'])
@permission_classes([IsAdmin])
def assign_achievement(request):
    """Admin assigns an achievement to a user"""
    user_id = request.data.get('user_id')
    achievement_id = request.data.get('achievement_id')
    
    if not user_id or not achievement_id:
        return Response(
            {'error': 'user_id and achievement_id are required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        user = User.objects.get(id=user_id)
        achievement = Achievement.objects.get(id=achievement_id, is_active=True)
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    except Achievement.DoesNotExist:
        return Response({'error': 'Achievement not found'}, status=status.HTTP_404_NOT_FOUND)
    
    # Create or get UserAchievement (get_or_create prevents duplicates)
    user_achievement, created = UserAchievement.objects.get_or_create(
        user=user,
        achievement=achievement
    )
    
    if created:
        return Response({
            'message': f'Achievement "{achievement.title}" assigned to {user.username}',
            'user_achievement': UserAchievementSerializer(user_achievement).data
        }, status=status.HTTP_201_CREATED)
    else:
        return Response({
            'message': f'User already has this achievement',
            'user_achievement': UserAchievementSerializer(user_achievement).data
        }, status=status.HTTP_200_OK)

