from rest_framework import serializers
from .models import Event, EventParticipant, EventTask
from users.serializers import UserPublicSerializer
from django.utils import timezone


class EventTaskSerializer(serializers.ModelSerializer):
    # hide correct_answer from non-admins
    correct_answer = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_response = serializers.SerializerMethodField()
    is_answered = serializers.SerializerMethodField()

    class Meta:
        model = EventTask
        fields = ['id', 'title', 'description', 'max_points', 'answer_type', 'correct_answer', 'created_at', 'has_response', 'is_answered']
        read_only_fields = ['created_at']

    def get_has_response(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                from .models import EventParticipant, EventTaskResponse
                participant = EventParticipant.objects.get(event=obj.event, user=request.user)
                return EventTaskResponse.objects.filter(task=obj, participant=participant).exists()
            except:
                return False
        return False

    def get_is_answered(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            try:
                from .models import EventParticipant, EventTaskResponse
                participant = EventParticipant.objects.get(event=obj.event, user=request.user)
                # Check if there's any response (correct or incorrect)
                return EventTaskResponse.objects.filter(task=obj, participant=participant).exists()
            except:
                return False
        return False


class EventSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    participants_count = serializers.SerializerMethodField()
    is_participating = serializers.SerializerMethodField()
    tasks = serializers.SerializerMethodField()
    badge = serializers.PrimaryKeyRelatedField(read_only=True)
    media_type = serializers.CharField(read_only=True)
    media_file = serializers.FileField(read_only=True)
    thumbnail = serializers.ImageField(required=False, allow_null=True)
    thumbnail_url = serializers.SerializerMethodField()
    event_started = serializers.SerializerMethodField()
    
    class Meta:
        model = Event
        fields = [
            'id', 'title', 'description', 'event_type', 'start_date',
            'end_date', 'points_reward', 'created_by', 'created_by_username',
            'participants_count', 'is_participating', 'is_active', 'created_at',
            'tasks', 'badge', 'media_type', 'media_file', 'thumbnail', 'thumbnail_url',
            'event_started', 'hide_tasks_until_start'
        ]
        read_only_fields = ['created_by', 'created_at', 'created_by_username', 'participants_count', 'is_active']
    
    def get_thumbnail_url(self, obj):
        if obj.thumbnail:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.thumbnail.url)
            return obj.thumbnail.url
        return None
    
    def get_participants_count(self, obj):
        return obj.participants.count()
    
    def get_is_participating(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return EventParticipant.objects.filter(
                event=obj,
                user=request.user
            ).exists()
        return False
    
    def get_event_started(self, obj):
        return timezone.now() >= obj.start_date
    
    def get_tasks(self, obj):
        # Only show tasks if event has started or if hide_tasks_until_start is False
        event_started = timezone.now() >= obj.start_date
        if event_started or not obj.hide_tasks_until_start:
            tasks = EventTask.objects.filter(event=obj).order_by('id')
            return EventTaskSerializer(tasks, many=True).data
        return []


class EventParticipantSerializer(serializers.ModelSerializer):
    user = UserPublicSerializer(read_only=True)
    event_title = serializers.CharField(source='event.title', read_only=True)
    awarded_badge = serializers.SerializerMethodField()
    score = serializers.SerializerMethodField()  # Use points_earned as score for events
    
    class Meta:
        model = EventParticipant
        fields = [
            'id', 'event', 'event_title', 'user', 'submission',
            'score', 'is_winner', 'points_earned', 'awarded_badge', 'participated_at'
        ]
        read_only_fields = ['user', 'score', 'is_winner', 'points_earned', 'awarded_badge', 'participated_at']

    def get_score(self, obj):
        # For events, use points_earned as the score
        return obj.points_earned

    def get_awarded_badge(self, obj):
        if obj.awarded_badge:
            return {'id': obj.awarded_badge.id, 'title': obj.awarded_badge.title}
        return None


