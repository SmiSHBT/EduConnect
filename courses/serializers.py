from rest_framework import serializers
import json
from .models import (
    Category, Subcategory, Course, Lesson, Task,
    UserCourseProgress, UserLessonProgress, UserTaskAttempt
)


class CategorySerializer(serializers.ModelSerializer):
    subcategories_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'icon', 'subcategories_count', 'created_at']
    
    def get_subcategories_count(self, obj):
        return obj.subcategories.count()


class SubcategorySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    courses_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Subcategory
        fields = ['id', 'category', 'category_name', 'name', 'description', 'courses_count', 'created_at']
    
    def get_courses_count(self, obj):
        return obj.courses.filter(is_active=True).count()


class TaskSerializer(serializers.ModelSerializer):
    is_completed = serializers.SerializerMethodField()
    is_blocked = serializers.SerializerMethodField()
    
    class Meta:
        model = Task
        fields = [
            'id', 'lesson', 'title', 'description', 'task_type',
            'points_reward', 'order', 'is_completed', 'is_blocked', 'created_at'
        ]
        read_only_fields = ['correct_answer', 'acceptable_variations']
    
    def get_is_completed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserTaskAttempt.objects.filter(
                user=request.user,
                task=obj,
                is_correct=True
            ).exists()
        return False

    def get_is_blocked(self, obj):
        """Indicates the user has a prior incorrect attempt on this task and cannot re-attempt it."""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return UserTaskAttempt.objects.filter(
                user=request.user,
                task=obj,
                is_correct=False
            ).exists()
        return False


class LessonSerializer(serializers.ModelSerializer):
    tasks = TaskSerializer(many=True, read_only=True)
    tasks_count = serializers.SerializerMethodField()
    is_completed = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    video_file_url = serializers.SerializerMethodField()
    video_file = serializers.FileField(required=False, allow_null=True, write_only=True)
    
    class Meta:
        model = Lesson
        fields = [
            'id', 'course', 'title', 'description', 'video_url', 'video_file', 'video_file_url',
            'text_content', 'learning_objectives', 'order', 'estimated_duration',
            'points_reward', 'tasks', 'tasks_count', 'is_completed', 'progress', 'created_at'
        ]
    
    def get_video_file_url(self, obj):
        if obj.video_file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.video_file.url)
            return obj.video_file.url
        return None
    
    def get_tasks_count(self, obj):
        return obj.tasks.count()
    
    def get_is_completed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            progress = UserLessonProgress.objects.filter(
                user=request.user,
                lesson=obj
            ).first()
            return progress.is_completed if progress else False
        return False
    
    def get_progress(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            progress = UserLessonProgress.objects.filter(
                user=request.user,
                lesson=obj
            ).first()
            if progress:
                total_tasks = obj.tasks.count()
                completed_tasks = UserTaskAttempt.objects.filter(
                    user=request.user,
                    task__lesson=obj,
                    is_correct=True
                ).count()
                return {
                    'time_spent': progress.time_spent,
                    'tasks_completed': completed_tasks,
                    'total_tasks': total_tasks,
                    'completion_percentage': round((completed_tasks / total_tasks * 100) if total_tasks > 0 else 0, 2)
                }
        return None


class CourseSerializer(serializers.ModelSerializer):
    subcategory_name = serializers.CharField(source='subcategory.name', read_only=True)
    category_name = serializers.CharField(source='subcategory.category.name', read_only=True)
    lessons = LessonSerializer(many=True, read_only=True)
    lessons_count = serializers.SerializerMethodField()
    is_enrolled = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()
    price_tag = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    thumbnail = serializers.ImageField(required=False, allow_null=True, write_only=True)
    
    class Meta:
        model = Course
        fields = [
            'id', 'subcategory', 'subcategory_name', 'category_name', 'title',
            'description', 'course_type', 'price_points', 'price_money', 'price_tag',
            'thumbnail', 'thumbnail_url', 'lessons', 'lessons_count', 'is_enrolled', 'progress',
            'created_by', 'created_at', 'updated_at', 'is_active'
        ]
    
    def get_thumbnail_url(self, obj):
        if obj.thumbnail:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.thumbnail.url)
            return obj.thumbnail.url
        return None
    
    def get_lessons_count(self, obj):
        return obj.lessons.count()
    
    def get_is_enrolled(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            progress = UserCourseProgress.objects.filter(
                user=request.user,
                course=obj
            ).first()
            return progress.is_enrolled if progress else False
        return False
    
    def get_progress(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            progress = UserCourseProgress.objects.filter(
                user=request.user,
                course=obj
            ).first()
            if progress:
                return {
                    'is_completed': progress.is_completed,
                    'progress_percentage': progress.progress_percentage
                }
        return None

    def get_price_tag(self, obj):
        """Return a memorable, unique price tag for paid courses."""
        # For uniqueness and memorability we combine points, money (cents) and course id
        try:
            cents = int(round((obj.price_money or 0) * 100))
        except Exception:
            cents = 0
        return f"P{obj.price_points}-M{cents}-C{obj.id}"


class CourseListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing courses (no nested lessons/tasks)."""
    subcategory_name = serializers.CharField(source='subcategory.name', read_only=True)
    category_name = serializers.CharField(source='subcategory.category.name', read_only=True)
    lessons_count = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            'id', 'subcategory', 'subcategory_name', 'category_name', 'title',
            'description', 'course_type', 'price_points', 'price_money', 'thumbnail_url',
            'lessons_count'
        ]

    def get_lessons_count(self, obj):
        return obj.lessons.count()

    def get_thumbnail_url(self, obj):
        if obj.thumbnail:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.thumbnail.url)
            return obj.thumbnail.url
        return None


class UserTaskAttemptSerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source='task.title', read_only=True)
    
    class Meta:
        model = UserTaskAttempt
        fields = [
            'id', 'task', 'task_title', 'user_answer', 'is_correct',
            'points_earned', 'attempted_at'
        ]
        read_only_fields = ['user', 'is_correct', 'points_earned']


class TaskSubmissionSerializer(serializers.Serializer):
    """Serializer for task submission"""
    task_id = serializers.IntegerField()
    user_answer = serializers.CharField()
    
    def validate_task_id(self, value):
        try:
            Task.objects.get(id=value)
        except Task.DoesNotExist:
            raise serializers.ValidationError("Task not found")
        return value


