from django.urls import path
from .views import (
    PremiumCoinPackageListView,
    purchase_premium_coins,
    PremiumCoinPurchaseHistoryView,
    PremiumCoinPackageDetailView,
    payme_payment_notification,
    click_purchase_premium_coins,
    click_payment_notification,
)

urlpatterns = [
    path('packages/', PremiumCoinPackageListView.as_view(), name='premium_packages'),
    path('purchase/', purchase_premium_coins, name='purchase_premium_coins'),
    path('purchases/', PremiumCoinPurchaseHistoryView.as_view(), name='purchase_history'),
    path('packages/<int:pk>/', PremiumCoinPackageDetailView.as_view(), name='premium_package_detail'),
    path('payme/notify/', payme_payment_notification, name='payme_notification'),
    path('click/purchase/', click_purchase_premium_coins, name='click_purchase_premium_coins'),
    path('click/notify/', click_payment_notification, name='click_notification'),
]
