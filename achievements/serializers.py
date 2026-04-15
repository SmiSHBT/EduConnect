from rest_framework import serializers
from .models import Achievement, UserAchievement


class AchievementSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    is_earned = serializers.SerializerMethodField()
    icon_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Achievement
        fields = [
            'id', 'title', 'description', 'icon', 'icon_url', 'points_reward',
            'created_by', 'created_by_username', 'is_earned', 'is_active', 'created_at'
        ]
        read_only_fields = ['created_by', 'created_at']
    
    def get_is_earned(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserAchievement.objects.filter(
                user=request.user,
                achievement=obj
            ).exists()
        return False
    
    def get_icon_url(self, obj):
        if obj.icon:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.icon.url)
            return obj.icon.url
        return None


class UserAchievementSerializer(serializers.ModelSerializer):
    achievement = AchievementSerializer(read_only=True)
    achievement_title = serializers.CharField(source='achievement.title', read_only=True)
    
    class Meta:
        model = UserAchievement
        fields = ['id', 'user', 'achievement', 'achievement_title', 'earned_at']
        read_only_fields = ['user', 'earned_at']
    
    def to_representation(self, instance):
        # Ensure achievement is serialized with context for icon_url
        ret = super().to_representation(instance)
        if instance.achievement:
            achievement_serializer = AchievementSerializer(instance.achievement, context=self.context)
            ret['achievement'] = achievement_serializer.data
        return ret


