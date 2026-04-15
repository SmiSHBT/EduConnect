from django.urls import path
from .views import (
    EventListView,
    EventDetailView,
    participate_event,
    submit_event,
    EventLeaderboardView,
    UserEventParticipationsView,
    rate_event,
    EventTaskCreateView,
    submit_task_answer,
    finalize_event,
    update_participant,
)

urlpatterns = [
    path('', EventListView.as_view(), name='event_list'),
    path('<int:pk>/', EventDetailView.as_view(), name='event_detail'),
    path('<int:event_id>/participate/', participate_event, name='participate_event'),
    path('<int:event_id>/submit/', submit_event, name='submit_event'),
    path('leaderboard/', EventLeaderboardView.as_view(), name='event_leaderboard'),
    path('my-participations/', UserEventParticipationsView.as_view(), name='user_event_participations'),
    path('<int:event_id>/rate/', rate_event, name='rate_event'),
    path('<int:event_id>/tasks/', EventTaskCreateView.as_view(), name='event_task_create'),
    path('<int:event_id>/tasks/<int:task_id>/submit/', submit_task_answer, name='event_task_submit'),
    path('<int:event_id>/finalize/', finalize_event, name='finalize_event'),
    path('<int:event_id>/participants/<int:participant_id>/update/', update_participant, name='event_participant_update'),
]


