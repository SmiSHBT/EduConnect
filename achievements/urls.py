from django.urls import path
from .views import (
    AchievementListView,
    AchievementDetailView,
    UserAchievementsView,
    assign_achievement,
)

urlpatterns = [
    path('', AchievementListView.as_view(), name='achievement_list'),
    path('<int:pk>/', AchievementDetailView.as_view(), name='achievement_detail'),
    path('user/', UserAchievementsView.as_view(), name='user_achievements'),
    path('assign/', assign_achievement, name='assign_achievement'),
]


