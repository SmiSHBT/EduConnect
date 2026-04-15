from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.utils import timezone
from django.conf import settings
from .models import PremiumCoinPackage, PremiumCoinPurchase
from .serializers import PremiumCoinPackageSerializer, PremiumCoinPurchaseSerializer
from .payme_service import PayMeService
from .click_service import ClickService
from users.models import User


class PremiumCoinPackageListView(generics.ListAPIView):
    """List all active premium coin packages"""
    queryset = PremiumCoinPackage.objects.filter(is_active=True)
    serializer_class = PremiumCoinPackageSerializer
    permission_classes = [permissions.AllowAny]


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def purchase_premium_coins(request):
    """Create PayMe payment request for premium coins purchase"""
    package_id = request.data.get('package_id')

    if not package_id:
        return Response({'error': 'Package ID is required'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        package = PremiumCoinPackage.objects.get(id=package_id, is_active=True)
    except PremiumCoinPackage.DoesNotExist:
        return Response({'error': 'Package not found'}, status=status.HTTP_404_NOT_FOUND)

    # Check if PayMe is configured
    if not settings.PAYME_MERCHANT_ID or not settings.PAYME_SECRET_KEY:
        return Response({'error': 'Payment system not configured'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    # Create PayMe payment request
    payment_request = PayMeService.create_payment_request(package, request.user, request)

    # Create purchase record with pending status
    purchase = PremiumCoinPurchase.objects.create(
        user=request.user,
        package=package,
        coins_amount=package.coins_amount,
        price_usd=package.price_usd,
        status='pending',
        payment_id=payment_request['transaction_id']
    )

    return Response({
        'message': 'Payment request created',
        'payment_url': payment_request['payment_url'],
        'transaction_id': payment_request['transaction_id'],
        'purchase': PremiumCoinPurchaseSerializer(purchase).data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
def payme_payment_notification(request):
    """Handle PayMe payment notifications"""
    try:
        notification_data = request.data

        # Process the payment notification
        purchase = PayMeService.process_payment_notification(notification_data)

        return Response({
            'status': 'success',
            'message': f'Payment notification processed for transaction {purchase.payment_id}'
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def click_purchase_premium_coins(request):
    """Create Click payment request for premium coins purchase"""
    package_id = request.data.get('package_id')

    if not package_id:
        return Response({'error': 'Package ID is required'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        package = PremiumCoinPackage.objects.get(id=package_id, is_active=True)
    except PremiumCoinPackage.DoesNotExist:
        return Response({'error': 'Package not found'}, status=status.HTTP_404_NOT_FOUND)

    # Check if Click is configured
    if not settings.CLICK_SERVICE_ID or not settings.CLICK_SECRET_KEY:
        return Response({'error': 'Payment system not configured - missing service ID or secret key'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    # Create Click payment request
    payment_request = ClickService.create_payment_request(package, request.user, request)

    return Response({
        'message': 'Payment request created',
        'payment_url': payment_request['payment_url'],
        'transaction_id': payment_request['transaction_id'],
        'purchase': PremiumCoinPurchaseSerializer(payment_request['purchase']).data
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
def click_payment_notification(request):
    """Handle Click payment notifications"""
    try:
        notification_data = request.data

        # Process the payment notification
        purchase = ClickService.process_payment_notification(notification_data)

        return Response({
            'status': 'success',
            'message': f'Payment notification processed for transaction {purchase.payment_id}'
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PremiumCoinPurchaseHistoryView(generics.ListAPIView):
    """Get user's purchase history"""
    serializer_class = PremiumCoinPurchaseSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return PremiumCoinPurchase.objects.filter(user=self.request.user).order_by('-created_at')


class PremiumCoinPackageDetailView(generics.RetrieveAPIView):
    """Retrieve a single premium coin package by ID"""
    queryset = PremiumCoinPackage.objects.filter(is_active=True)
    serializer_class = PremiumCoinPackageSerializer
    permission_classes = [permissions.AllowAny]



