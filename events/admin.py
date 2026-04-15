from django.contrib import admin
from .models import Event, EventTask, EventParticipant


class EventTaskInline(admin.TabularInline):
    model = EventTask
    extra = 1
    fields = ('title', 'description', 'max_points', 'answer_type', 'correct_answer')
    readonly_fields = ()


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['title', 'event_type', 'start_date', 'end_date', 'points_reward', 'is_active']
    list_filter = ['event_type', 'is_active', 'start_date']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at']
    inlines = [EventTaskInline]

    def save_model(self, request, obj, form, change):
        # Save the parent first; defer validation about inlines to save_related
        super().save_model(request, obj, form, change)

    def save_related(self, request, form, formsets, change):
        # inlines have just been saved - now we can validate that active events have tasks
        super().save_related(request, form, formsets, change)
        from django.core.exceptions import ValidationError
        obj = form.instance
        if obj.is_active and obj.tasks.count() == 0:
            raise ValidationError('Active events must have at least one task. Add tasks in the inline and save again.')


@admin.register(EventParticipant)
class EventParticipantAdmin(admin.ModelAdmin):
    list_display = ['user', 'event', 'score', 'is_winner', 'points_earned', 'awarded_badge', 'participated_at']
    list_editable = ['score', 'is_winner', 'points_earned', 'awarded_badge']
    list_filter = ['is_winner', 'event', 'participated_at']
    search_fields = ['user__username', 'event__title']
    readonly_fields = ['participated_at']
    # allow editing awarded_badge directly in admin change list
    autocomplete_fields = ['awarded_badge']

