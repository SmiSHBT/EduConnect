from rest_framework import serializers
from .models import EventTask, EventTaskResponse


class EventTaskResponseSerializer(serializers.ModelSerializer):
    participant = serializers.SerializerMethodField()

    class Meta:
        model = EventTaskResponse
        fields = ['id', 'task', 'participant', 'answer', 'is_correct', 'points_awarded', 'submitted_at']
        read_only_fields = ['participant', 'is_correct', 'points_awarded', 'submitted_at']

    def get_participant(self, obj):
        return {'id': obj.participant.user.id, 'username': obj.participant.user.username}


class EventTaskSubmitSerializer(serializers.Serializer):
    answer = serializers.CharField()

    def validate(self, attrs):
        # ensure task exists and event is open
        task = self.context.get('task')
        participant = self.context.get('participant')
        if not task:
            raise serializers.ValidationError('Task not found')
        answer = attrs.get('answer')
        if task.answer_type == 'choice':
            # validate against stored choice values (comma-separated)
            choices = [c.strip() for c in (task.choices or '').split(',') if c.strip()]
            if answer not in choices:
                raise serializers.ValidationError('Invalid choice')
        return attrs
