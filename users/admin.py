from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, UserProfile


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'role', 'points', 'current_streak', 'lessons_completed']
    list_editable = ['points']
    search_fields = ['username', 'email']
    list_filter = ['role', 'main_interest', 'created_at']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Additional Info', {
            'fields': ('role', 'bio', 'avatar', 'main_interest', 'points',
                      'current_streak', 'longest_streak', 'last_activity_date')
        }),
        ('Statistics', {
            'fields': ('lessons_completed', 'tasks_solved', 'tasks_attempted', 'total_time_spent')
        }),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'achievements_count', 'events_participated', 'events_won']


