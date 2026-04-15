from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    RegisterView,
    login_view,
    UserProfileView,
    UserPublicProfileView,
    UserListView,
    admin_user_search,
    admin_set_points,
    user_stats,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', login_view, name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('profile/', UserProfileView.as_view(), name='user_profile'),
    path('users/', UserListView.as_view(), name='user_list'),
    path('users/stats/', user_stats, name='user_stats'),
    path('users/<int:id>/', UserPublicProfileView.as_view(), name='user_public_profile'),
    path('admin/users/search/', admin_user_search, name='admin_user_search'),
    path('admin/users/<int:user_id>/set_points/', admin_set_points, name='admin_set_points'),
]


