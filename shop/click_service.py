import hashlib
import hmac
import json
import requests
import uuid
from datetime import datetime
from django.conf import settings
from django.urls import reverse
from .models import PremiumCoinPurchase


class ClickService:

    @staticmethod
    def generate_signature(data, secret_key):
        sorted_keys = sorted(data.keys())
        signature_string = ''.join([f"{key}={data[key]}" for key in sorted_keys])

        signature = hmac.new(
            secret_key.encode('utf-8'),
            signature_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        return signature

    @staticmethod
    def create_payment_request(package, user, request):
        transaction_id = f"click_{uuid.uuid4().hex[:16]}"

        payment_data = {
            'service_id': settings.CLICK_SERVICE_ID,
            'transaction_id': transaction_id,
            'amount': str(package.price_usd),
            'currency': 'USD',
            'description': f'Purchase {package.total_coins} PremEdu Coins',
            'return_url': settings.CLICK_RETURN_URL,
            'notify_url': settings.CLICK_NOTIFY_URL,
            'customer_email': user.email,
            'customer_name': user.username,
            'timestamp': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        }

        if settings.CLICK_MERCHANT_ID:
            payment_data['merchant_id'] = settings.CLICK_MERCHANT_ID


        base_url = f"https://my.click.uz/services/pay?service_id={settings.CLICK_SERVICE_ID}&amount={package.price_usd}&transaction_param={transaction_id}&return_url={settings.CLICK_RETURN_URL}"
        
        if settings.CLICK_MERCHANT_ID:
            base_url += f"&merchant_id={settings.CLICK_MERCHANT_ID}"
            
        payment_url = base_url

        purchase = PremiumCoinPurchase.objects.create(
            user=user,
            package=package,
            coins_amount=package.total_coins,
            price_usd=package.price_usd,
            status='pending',
            payment_id=transaction_id
        )

        return {
            'payment_url': payment_url,
            'transaction_id': transaction_id,
            'purchase': purchase
        }

    @staticmethod
    def process_payment_notification(notification_data):
        received_signature = notification_data.get('sign')
        data_to_sign = {k: v for k, v in notification_data.items() if k != 'sign'}
        expected_signature = ClickService.generate_signature(data_to_sign, settings.CLICK_SECRET_KEY)

        if received_signature != expected_signature:
            raise ValueError('Invalid signature')

        transaction_id = notification_data.get('transaction_id')
        status = notification_data.get('status')

        try:
            purchase = PremiumCoinPurchase.objects.get(payment_id=transaction_id)
        except PremiumCoinPurchase.DoesNotExist:
            raise ValueError('Purchase not found')

        if status == 'completed':
            purchase.status = 'completed'
            purchase.save()

            purchase.user.coins += purchase.coins_amount
            purchase.user.save()
        elif status == 'failed':
            purchase.status = 'failed'
            purchase.save()

        return purchase