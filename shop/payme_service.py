"""
PayMe Business Payment Integration
"""
import hashlib
import hmac
import json
import requests
import uuid
from datetime import datetime
from django.conf import settings
from django.urls import reverse


class PayMeService:
    """PayMe Business payment service"""

    @staticmethod
    def generate_signature(data, secret_key):
        """Generate HMAC-SHA256 signature for PayMe requests"""
        # Sort keys alphabetically and create signature string
        sorted_keys = sorted(data.keys())
        signature_string = ''.join([f"{key}={data[key]}" for key in sorted_keys])

        # Create HMAC-SHA256 signature
        signature = hmac.new(
            secret_key.encode('utf-8'),
            signature_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        return signature

    @staticmethod
    def create_payment_request(package, user, request):
        """Create a payment request for PayMe"""
        # Generate unique transaction ID
        transaction_id = f"educonnect_{uuid.uuid4().hex[:16]}"

        # Prepare payment data
        payment_data = {
            'merchant_id': settings.PAYME_MERCHANT_ID,
            'transaction_id': transaction_id,
            'amount': str(package.price_usd),
            'currency': 'USD',
            'description': f'Purchase {package.total_coins} PremEdu Coins',
            'return_url': settings.PAYME_RETURN_URL,
            'notify_url': settings.PAYME_NOTIFY_URL,
            'customer_email': user.email,
            'customer_name': user.username,
            'timestamp': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        }

        # Generate signature
        signature = PayMeService.generate_signature(payment_data, settings.PAYME_SECRET_KEY)
        payment_data['signature'] = signature

        return {
            'transaction_id': transaction_id,
            'payment_data': payment_data,
            'payment_url': f"{settings.PAYME_API_URL}/pay?{requests.utils.urlencode(payment_data)}"
        }

    @staticmethod
    def verify_payment_notification(notification_data):
        """Verify PayMe payment notification"""
        # Extract signature from notification
        received_signature = notification_data.pop('signature', '')

        # Generate expected signature
        expected_signature = PayMeService.generate_signature(
            notification_data,
            settings.PAYME_SECRET_KEY
        )

        # Compare signatures
        return hmac.compare_digest(received_signature, expected_signature)

    @staticmethod
    def process_payment_notification(notification_data):
        """Process PayMe payment notification"""
        if not PayMeService.verify_payment_notification(notification_data.copy()):
            raise ValueError("Invalid payment notification signature")

        transaction_id = notification_data.get('transaction_id')
        status = notification_data.get('status')
        amount = notification_data.get('amount')

        # Find the purchase record
        from .models import PremiumCoinPurchase
        try:
            purchase = PremiumCoinPurchase.objects.get(payment_id=transaction_id)
        except PremiumCoinPurchase.DoesNotExist:
            raise ValueError(f"Purchase not found for transaction {transaction_id}")

        # Update purchase status based on payment status
        if status == 'completed':
            purchase.status = 'completed'
            purchase.completed_at = datetime.utcnow()

            # Add coins to user
            total_coins = purchase.package.coins_amount + purchase.package.bonus_coins
            purchase.user.premium_edu_coins += total_coins
            purchase.user.save()

        elif status == 'failed':
            purchase.status = 'failed'
        elif status == 'cancelled':
            purchase.status = 'cancelled'

        purchase.save()

        return purchase