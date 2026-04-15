from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Event(models.Model):
    """Events: challenges, contests, competitions"""
    EVENT_TYPE_CHOICES = [
        ('speed', 'Speed Challenge'),
        ('problem_solving', 'Problem Solving Contest'),
        ('project', 'Project Competition'),
    ]
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    event_type = models.CharField(max_length=20, choices=EVENT_TYPE_CHOICES)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    points_reward = models.IntegerField(default=0)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_events')
    badge = models.ForeignKey('achievements.Achievement', on_delete=models.SET_NULL, null=True, blank=True, related_name='event_badges')
    media_type = models.CharField(max_length=10, choices=[('video', 'Video'), ('image', 'Image'), ('text', 'Text')], default='text')
    media_file = models.FileField(upload_to='event_media/', null=True, blank=True)
    thumbnail = models.ImageField(upload_to='event_thumbnails/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    hide_tasks_until_start = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'events'
    
    def __str__(self):
        return self.title

    def clean(self):
        # Validate media requirement: if media_type is video or image, ensure a media_file is uploaded
        from django.core.exceptions import ValidationError
        if self.media_type in ('video', 'image') and not self.media_file:
            raise ValidationError({'media_file': 'A media file is required for the selected media type.'})


class EventTask(models.Model):
    """Tasks associated with an event (admin-created)"""
    ANSWER_TYPE_CHOICES = [
        ('text', 'Text'),
        ('code', 'Code'),
        ('choice', 'Choice'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    max_points = models.IntegerField(default=0)
    answer_type = models.CharField(max_length=10, choices=ANSWER_TYPE_CHOICES, default='text')
    correct_answer = models.TextField(blank=True, help_text='Admin-only: correct answer to evaluate submissions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'event_tasks'

    def __str__(self):
        return f"{self.event.title} - {self.title}"


class EventTaskResponse(models.Model):
    """Participant's response to an event task"""
    task = models.ForeignKey(EventTask, on_delete=models.CASCADE, related_name='responses')
    participant = models.ForeignKey('EventParticipant', on_delete=models.CASCADE, related_name='responses')
    answer = models.TextField()
    is_correct = models.BooleanField(default=False)
    points_awarded = models.IntegerField(default=0)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'event_task_responses'
        ordering = ['submitted_at']

    def __str__(self):
        return f"{self.participant.user.username} - {self.task.title} @ {self.submitted_at}"


class EventParticipant(models.Model):
    """Track event participation"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='event_participations')
    submission = models.TextField(blank=True)
    score = models.IntegerField(default=0)
    is_winner = models.BooleanField(default=False)
    points_earned = models.IntegerField(default=0)
    awarded_badge = models.ForeignKey('achievements.Achievement', on_delete=models.SET_NULL, null=True, blank=True)
    participated_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'event_participants'
        unique_together = ['event', 'user']
    
    def __str__(self):
        return f"{self.user.username} - {self.event.title}"


# Signals to handle badge/points changes applied through admin or other paths
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver

@receiver(pre_save, sender=EventParticipant)
def eventparticipant_pre_save(sender, instance, **kwargs):
    # capture previous values to compare after save
    if not instance.pk:
        instance._prev_awarded_badge_id = None
        instance._prev_points_earned = 0
        instance._prev_is_winner = False
        return
    try:
        prev = EventParticipant.objects.get(pk=instance.pk)
        instance._prev_awarded_badge_id = prev.awarded_badge_id
        instance._prev_points_earned = prev.points_earned
        instance._prev_is_winner = prev.is_winner
    except EventParticipant.DoesNotExist:
        instance._prev_awarded_badge_id = None
        instance._prev_points_earned = 0
        instance._prev_is_winner = False


@receiver(post_save, sender=EventParticipant)
def eventparticipant_post_save(sender, instance, created, **kwargs):
    # If awarded_badge was just set, ensure UserAchievement exists (signal will credit points)
    prev_badge = getattr(instance, '_prev_awarded_badge_id', None)
    try:
        if instance.awarded_badge_id and instance.awarded_badge_id != prev_badge:
            from achievements.models import UserAchievement
            UserAchievement.objects.get_or_create(user=instance.user, achievement=instance.awarded_badge)
            # notify user
            try:
                import requests, os
                REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
                msg = f"You received an award: {instance.awarded_badge.title} from event {instance.event.title}"
                requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                    'userId': instance.user.id,
                    'type': 'award',
                    'message': msg,
                    'data': {'event_id': instance.event.id, 'badge_id': instance.awarded_badge.id}
                }, timeout=3)
            except Exception:
                pass
    except Exception:
        pass

    # if points changed, update user points and notify
    prev_pts = getattr(instance, '_prev_points_earned', 0) or 0
    if instance.points_earned != prev_pts:
        diff = instance.points_earned - prev_pts
        if diff != 0:
            try:
                instance.user.points += diff
                instance.user.save()
            except Exception:
                pass
            # notify about points change
            try:
                import requests, os
                REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
                msg = f"You received {diff} points for {instance.event.title}" if diff > 0 else f"Your points for {instance.event.title} have been updated."
                requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                    'userId': instance.user.id,
                    'type': 'points_update',
                    'message': msg,
                    'data': {'event_id': instance.event.id, 'points': instance.points_earned}
                }, timeout=3)
            except Exception:
                pass

    # notify when marked as winner
    prev_win = getattr(instance, '_prev_is_winner', False)
    if instance.is_winner and not prev_win:
        try:
            import requests, os
            REALTIME_URL = os.environ.get('REALTIME_URL', 'http://localhost:3001')
            msg = f"CONGRATULATIONS! You were marked as winner in {instance.event.title} and earned {instance.points_earned} points"
            requests.post(f"{REALTIME_URL}/api/notifications/send", json={
                'userId': instance.user.id,
                'type': 'event_award',
                'message': msg,
                'data': {'event_id': instance.event.id, 'points': instance.points_earned}
            }, timeout=3)
        except Exception:
            pass

