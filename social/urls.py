from django.urls import path
from .views import (
    send_friend_request,
    respond_friend_request,
    remove_friend,
    remove_friend_by_user,
    FriendListView,
    FriendRequestListView,
    ChatMessageListView,
    send_message,
    mark_messages_read,
    UserSearchView,
    block_user,
    unblock_user,
    BlockedUsersListView,
    report_user,
    ReportsListView,
    update_report_status,
    ban_user,
    unban_user,
    BannedUsersListView,
)

urlpatterns = [
    path('friends/request/<int:user_id>/', send_friend_request, name='send_friend_request'),
    path('friends/respond/<int:friendship_id>/', respond_friend_request, name='respond_friend_request'),
    path('friends/remove/<int:friendship_id>/', remove_friend, name='remove_friend'),
    path('friends/remove-by-user/<int:user_id>/', remove_friend_by_user, name='remove_friend_by_user'),
    path('friends/', FriendListView.as_view(), name='friend_list'),
    path('friends/requests/', FriendRequestListView.as_view(), name='friend_request_list'),
    path('chat/messages/', ChatMessageListView.as_view(), name='chat_messages'),
    path('chat/send/', send_message, name='send_message'),
    path('chat/read/<int:user_id>/', mark_messages_read, name='mark_messages_read'),
    path('users/search/', UserSearchView.as_view(), name='user_search'),
    # Blocking endpoints
    path('block/<int:user_id>/', block_user, name='block_user'),
    path('unblock/<int:user_id>/', unblock_user, name='unblock_user'),
    path('blocked/', BlockedUsersListView.as_view(), name='blocked_users'),
    # Reporting endpoints
    path('report/<int:user_id>/', report_user, name='report_user'),
    path('reports/', ReportsListView.as_view(), name='reports_list'),
    path('reports/<int:report_id>/update/', update_report_status, name='update_report_status'),
    # Banning endpoints (admin only)
    path('ban/<int:user_id>/', ban_user, name='ban_user'),
    path('unban/<int:user_id>/', unban_user, name='unban_user'),
    path('banned/', BannedUsersListView.as_view(), name='banned_users'),
]


