from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class PremiumCoinPackage(models.Model):
    """Premium EduCoin packages available for purchase"""
    name = models.CharField(max_length=100)
    coins_amount = models.IntegerField(help_text='Number of PremEdu coins in this package')
    price_usd = models.DecimalField(max_digits=10, decimal_places=2, help_text='Price in USD')
    bonus_coins = models.IntegerField(default=0, help_text='Bonus coins included')
    is_active = models.BooleanField(default=True)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'premium_coin_packages'
        ordering = ['display_order', 'price_usd']
    
    def __str__(self):
        return f"{self.name} - {self.coins_amount} PremEdu Coins (${self.price_usd})"


class PremiumCoinPurchase(models.Model):
    """Track premium coin purchases"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='premium_purchases')
    package = models.ForeignKey(PremiumCoinPackage, on_delete=models.SET_NULL, null=True)
    coins_amount = models.IntegerField()
    price_usd = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_id = models.CharField(max_length=255, blank=True, null=True, help_text='Payment processor transaction ID')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'premium_coin_purchases'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.coins_amount} PremEdu Coins - ${self.price_usd} ({self.status})"
