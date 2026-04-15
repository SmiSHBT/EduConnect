from rest_framework import serializers
from .models import PremiumCoinPackage, PremiumCoinPurchase
from users.serializers import UserPublicSerializer


class PremiumCoinPackageSerializer(serializers.ModelSerializer):
    total_coins = serializers.SerializerMethodField()
    
    class Meta:
        model = PremiumCoinPackage
        fields = ['id', 'name', 'coins_amount', 'price_usd', 'bonus_coins', 'total_coins', 'is_active', 'display_order']
        read_only_fields = ['total_coins']
    
    def get_total_coins(self, obj):
        return obj.coins_amount + obj.bonus_coins


class PremiumCoinPurchaseSerializer(serializers.ModelSerializer):
    user_info = UserPublicSerializer(source='user', read_only=True)
    package_name = serializers.CharField(source='package.name', read_only=True)
    
    class Meta:
        model = PremiumCoinPurchase
        fields = ['id', 'user_info', 'package_name', 'coins_amount', 'price_usd', 'status', 'created_at', 'completed_at']
        read_only_fields = ['user_info', 'package_name', 'created_at', 'completed_at']
