from django.contrib import admin
from .models import PremiumCoinPackage, PremiumCoinPurchase


@admin.register(PremiumCoinPackage)
class PremiumCoinPackageAdmin(admin.ModelAdmin):
    list_display = ['name', 'coins_amount', 'bonus_coins', 'price_usd', 'is_active', 'display_order']
    list_editable = ['is_active', 'display_order', 'price_usd']
    list_filter = ['is_active']
    search_fields = ['name']


@admin.register(PremiumCoinPurchase)
class PremiumCoinPurchaseAdmin(admin.ModelAdmin):
    list_display = ['user', 'package', 'coins_amount', 'price_usd', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['user__username', 'payment_id']
    readonly_fields = ['created_at', 'completed_at']
