from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Achievement(models.Model):
    """Achievements that can be earned by users"""
    title = models.CharField(max_length=200)
    description = models.TextField()
    icon = models.ImageField(upload_to='achievements/', null=True, blank=True)
    points_reward = models.IntegerField(default=0)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_achievements')
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'achievements'
    
    def __str__(self):
        return self.title


class UserAchievement(models.Model):
    """Track user achievements"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_achievements')
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, related_name='user_achievements')
    earned_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'user_achievements'
        unique_together = ['user', 'achievement']
    
    def __str__(self):
        return f"{self.user.username} - {self.achievement.title}"


# Signals: when a UserAchievement is created, credit points and notify the user
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender='achievements.UserAchievement')
def user_achievement_created(sender, instance, created, **kwargs):
    if not created:
        return
    user = instance.user
    ach = instance.achievement
    try:
        if ach.points_reward:
            user.points += ach.points_reward
            user.save()
    except Exception:
        pass

    # send realtime notification
    try:
        import requests, os
        REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
        msg = f"You received an achievement: {ach.title} (+{ach.points_reward} pts)"
        requests.post(f"{REALTIME_URL}/api/notifications/send", json={
            'userId': user.id,
            'type': 'achievement',
            'message': msg,
            'data': {'achievement_id': ach.id, 'points': ach.points_reward}
        }, timeout=3)
    except Exception:
        pass


