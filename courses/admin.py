from django.contrib import admin
from .models import (
    Category, Subcategory, Course, Lesson, Task,
    UserCourseProgress, UserLessonProgress, UserTaskAttempt
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']


@admin.register(Subcategory)
class SubcategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'created_at']
    list_filter = ['category']
    search_fields = ['name']


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['title', 'subcategory', 'course_type', 'price_points', 'is_active', 'created_at']
    list_filter = ['course_type', 'is_active', 'subcategory']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ['title', 'course', 'order', 'points_reward', 'estimated_duration']
    list_filter = ['course']
    search_fields = ['title']
    ordering = ['course', 'order']

    def save_model(self, request, obj, form, change):
        # Validate model (calls clean) so admins cannot save invalid lessons
        obj.full_clean()
        super().save_model(request, obj, form, change)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'lesson', 'task_type', 'points_reward', 'order']
    list_filter = ['task_type', 'lesson__course']
    search_fields = ['title', 'description']
    ordering = ['lesson', 'order']


@admin.register(UserCourseProgress)
class UserCourseProgressAdmin(admin.ModelAdmin):
    list_display = ['user', 'course', 'is_enrolled', 'is_completed', 'progress_percentage']
    list_filter = ['is_enrolled', 'is_completed']
    search_fields = ['user__username', 'course__title']


@admin.register(UserLessonProgress)
class UserLessonProgressAdmin(admin.ModelAdmin):
    list_display = ['user', 'lesson', 'is_completed', 'time_spent']
    list_filter = ['is_completed']
    search_fields = ['user__username', 'lesson__title']


@admin.register(UserTaskAttempt)
class UserTaskAttemptAdmin(admin.ModelAdmin):
    list_display = ['user', 'task', 'is_correct', 'points_earned', 'attempted_at']
    list_filter = ['is_correct', 'attempted_at']
    search_fields = ['user__username', 'task__title']
    readonly_fields = ['attempted_at']


