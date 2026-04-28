from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction, DatabaseError
from django.db.models import Q, F
from decimal import Decimal
import uuid
import json
import logging

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend

from .models import (
    Order, OrderItem, OrderStatusHistory, DeliveryTracking,
    DeliveryLocationHistory, GroupBuy, GroupBuyParticipant, OfflineOrder
)
from .serializers import (
    OrderSerializer, OrderCreateSerializer, OrderItemSerializer,
    OrderStatusHistorySerializer, DeliveryTrackingSerializer,
    DeliveryLocationHistorySerializer, GroupBuySerializer,
    GroupBuyCreateSerializer, GroupBuyParticipantSerializer,
    OfflineOrderSerializer, OrderPreviewSerializer
)
from restaurant.models import Restaurant
from menu.models import Dish
from marketing.models import Coupon, UserCoupon, Promotion
from payment.models import Payment
from user.models import MemberProfile, PointTransaction, UserDishHistory

from services.order_service import (
    PriceService, InventoryService, PointsService, 
    MemberService, OrderCalculator
)
from utils.exceptions import (
    ValidationException, InventoryException, PointsException,
    BusinessException, custom_exception_handler
)
from utils.validators import (
    OrderIdValidator, UserIdValidator, RestaurantIdValidator,
    QuantityValidator, AmountValidator, PointsValidator,
    PhoneValidator, OrderStatusValidator, sanitize_string,
    validate_and_sanitize_dict
)

logger = logging.getLogger(__name__)


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'order_type', 'is_reservation', 'is_group_buy']
    search_fields = ['order_no', 'contact_name', 'contact_phone']
    ordering_fields = ['created_at', 'paid_at', 'total_amount']
    ordering = ['-created_at']

    def get_queryset(self):
        user = self.request.user
        
        if user.user_type == 'customer':
            return Order.objects.filter(user=user).select_related(
                'restaurant', 'address', 'coupon'
            ).prefetch_related('items')
        elif user.user_type == 'merchant':
            return Order.objects.filter(restaurant__owner=user).select_related(
                'restaurant', 'user', 'address'
            ).prefetch_related('items')
        elif user.user_type == 'admin':
            return Order.objects.select_related(
                'restaurant', 'user', 'address'
            ).prefetch_related('items').all()
        return Order.objects.none()


class OrderItemViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.user_type == 'customer':
            return OrderItem.objects.filter(order__user=user).select_related('order', 'dish')
        elif user.user_type == 'merchant':
            return OrderItem.objects.filter(order__restaurant__owner=user).select_related('order', 'dish')
        elif user.user_type == 'admin':
            return OrderItem.objects.select_related('order', 'dish').all()
        return OrderItem.objects.none()


class OrderStatusHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderStatusHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        order_id = self.request.query_params.get('order_id')
        if order_id:
            try:
                order_id_int = int(order_id)
                return OrderStatusHistory.objects.filter(
                    order_id=order_id_int
                ).select_related('order', 'operator').order_by('created_at')
            except (TypeError, ValueError):
                pass
        return OrderStatusHistory.objects.none()


class DeliveryTrackingViewSet(viewsets.ModelViewSet):
    serializer_class = DeliveryTrackingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.user_type == 'customer':
            return DeliveryTracking.objects.filter(
                order__user=user
            ).select_related('order', 'delivery_person')
        elif user.user_type in ['merchant', 'delivery']:
            return DeliveryTracking.objects.filter(
                delivery_person=user
            ).select_related('order')
        elif user.user_type == 'admin':
            return DeliveryTracking.objects.select_related(
                'order', 'delivery_person'
            ).all()
        return DeliveryTracking.objects.none()


class DeliveryLocationHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DeliveryLocationHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        tracking_id = self.request.query_params.get('tracking_id')
        if tracking_id:
            try:
                tracking_id_int = int(tracking_id)
                return DeliveryLocationHistory.objects.filter(
                    tracking_id=tracking_id_int
                ).select_related('tracking').order_by('-created_at')
            except (TypeError, ValueError):
                pass
        return DeliveryLocationHistory.objects.none()


class GroupBuyViewSet(viewsets.ModelViewSet):
    serializer_class = GroupBuySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return GroupBuy.objects.filter(
            status=GroupBuy.Status.PENDING
        ).select_related('initiator', 'restaurant')

    def get_serializer_class(self):
        if self.action == 'create':
            return GroupBuyCreateSerializer
        return GroupBuySerializer


class GroupBuyParticipantViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = GroupBuyParticipantSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        group_buy_id = self.request.query_params.get('group_buy_id')
        if group_buy_id:
            try:
                group_buy_id_int = int(group_buy_id)
                return GroupBuyParticipant.objects.filter(
                    group_buy_id=group_buy_id_int
                ).select_related('group_buy', 'user', 'order')
            except (TypeError, ValueError):
                pass
        return GroupBuyParticipant.objects.filter(
            user=self.request.user
        ).select_related('group_buy', 'order')


class OfflineOrderViewSet(viewsets.ModelViewSet):
    serializer_class = OfflineOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return OfflineOrder.objects.filter(
            user=self.request.user
        ).select_related('synced_order')


class CreateOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        data = serializer.validated_data
        
        restaurant_id = RestaurantIdValidator.validate(
            data['restaurant'].id if data.get('restaurant') else None,
            'restaurant_id'
        )
        restaurant = get_object_or_404(Restaurant, id=restaurant_id)
        
        items = data.pop('items', [])
        if not items:
            raise ValidationException('订单至少需要一个菜品', {'items': ['不能为空']})
        
        coupon_id = data.pop('coupon_id', None)
        if coupon_id:
            try:
                coupon_id = int(coupon_id)
            except (TypeError, ValueError):
                raise ValidationException('无效的优惠券ID', {'coupon_id': ['格式无效']})
        
        use_points = data.pop('use_points', False)
        
        calculator = OrderCalculator(
            user=user,
            restaurant=restaurant,
            items=items,
            coupon_id=coupon_id,
            use_points=use_points
        )
        
        try:
            calculation = calculator.calculate()
        except Exception as e:
            logger.error(f'Order calculation failed for user {user.id}: {e}')
            raise
        
        items_total = calculation['items_total']
        discount_amount = calculation['discount_amount']
        delivery_fee = calculation['delivery_fee']
        packaging_fee = calculation['packaging_fee']
        points_used = calculation['points_used']
        points_deduction = calculation['points_deduction']
        payable_amount = calculation['payable_amount']
        item_details = calculation['item_details']
        used_coupon = calculation['used_coupon']
        
        address = data.get('address')
        address_detail = ''
        if address:
            address_detail = sanitize_string(
                f'{address.province}{address.city}{address.district}{address.address}',
                max_length=500
            )
        
        contact_name = sanitize_string(data.get('contact_name', ''), max_length=50)
        contact_phone = data.get('contact_phone', user.phone)
        if contact_phone:
            contact_phone = PhoneValidator.validate(contact_phone, 'contact_phone')
        
        reserved_stock = {}
        
        try:
            reserved_stock = InventoryService.batch_reserve([
                {
                    'dish': item['dish'],
                    'quantity': item['quantity'],
                    'price': item['unit_price']
                }
                for item in item_details
            ])
            
            with transaction.atomic():
                order = Order.objects.create(
                    user=user,
                    restaurant=restaurant,
                    order_type=data.get('order_type', Order.OrderType.DELIVERY),
                    is_reservation=data.get('is_reservation', False),
                    reservation_time=data.get('reservation_time'),
                    is_group_buy=data.get('is_group_buy', False),
                    group_buy_id=data.get('group_buy_id'),
                    address=address,
                    address_detail=address_detail,
                    contact_name=contact_name,
                    contact_phone=contact_phone,
                    table_no=data.get('table_no'),
                    total_amount=items_total,
                    discount_amount=discount_amount,
                    delivery_fee=delivery_fee,
                    packaging_fee=packaging_fee,
                    payable_amount=payable_amount,
                    paid_amount=Decimal('0'),
                    coupon=used_coupon.coupon if used_coupon else None,
                    points_used=points_used,
                    points_deduction=points_deduction,
                    customer_remark=sanitize_string(
                        data.get('customer_remark', ''),
                        max_length=200
                    ),
                    source=Order.OrderSource.WECHAT_MINI
                )
                
                for item_detail in item_details:
                    dish = item_detail['dish']
                    OrderItem.objects.create(
                        order=order,
                        dish=dish,
                        dish_name=item_detail['dish_name'],
                        dish_image=dish.image if dish.image else None,
                        dish_image_url=dish.image.url if dish.image else None,
                        quantity=item_detail['quantity'],
                        unit_price=item_detail['unit_price'],
                        subtotal=item_detail['subtotal'],
                        selected_options=item_detail['selected_options'],
                        customer_remark=sanitize_string(
                            item_detail.get('customer_remark', ''),
                            max_length=100
                        )
                    )
                
                if used_coupon:
                    used_coupon.status = UserCoupon.Status.LOCKED
                    used_coupon.locked_at = timezone.now()
                    used_coupon.locked_order = order
                    used_coupon.save(update_fields=['status', 'locked_at', 'locked_order'])
                
                if points_used > 0:
                    PointsService.consume_points(user, points_used, order.order_no)
                
                OrderStatusHistory.objects.create(
                    order=order,
                    status=order.status,
                    operator_type='system',
                    remark='订单已创建'
                )
                
                logger.info(f'Order created successfully: {order.order_no} for user {user.id}')
                
                return Response({
                    'order_no': order.order_no,
                    'order_id': order.id,
                    'payable_amount': float(payable_amount),
                    'total_amount': float(items_total),
                    'discount_amount': float(discount_amount),
                    'delivery_fee': float(delivery_fee),
                    'packaging_fee': float(packaging_fee),
                    'points_deduction': float(points_deduction),
                    'points_used': points_used
                }, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            if reserved_stock:
                try:
                    InventoryService.batch_release(reserved_stock)
                except Exception as release_error:
                    logger.error(
                        f'Failed to release stock after order creation error: {release_error}'
                    )
            
            logger.error(f'Order creation failed for user {user.id}: {e}', exc_info=True)
            raise


class OrderPreviewView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = OrderPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        restaurant_id = RestaurantIdValidator.validate(
            data.get('restaurant_id'), 'restaurant_id'
        )
        restaurant = get_object_or_404(Restaurant, id=restaurant_id)
        
        items = data['items']
        coupon_id = data.get('coupon_id')
        if coupon_id:
            try:
                coupon_id = int(coupon_id)
            except (TypeError, ValueError):
                coupon_id = None
        
        use_points = data.get('use_points', False)
        
        calculator = OrderCalculator(
            user=request.user,
            restaurant=restaurant,
            items=items,
            coupon_id=coupon_id,
            use_points=use_points
        )
        
        calculation = calculator.calculate()
        
        item_details = []
        for item in calculation['item_details']:
            dish = item['dish']
            item_details.append({
                'dish_id': dish.id,
                'dish_name': dish.name,
                'dish_image': dish.image.url if dish.image else None,
                'quantity': item['quantity'],
                'unit_price': float(item['unit_price']),
                'subtotal': float(item['subtotal']),
                'selected_options': item['selected_options']
            })
        
        available_coupons = []
        user_coupons = UserCoupon.objects.filter(
            user=request.user,
            status=UserCoupon.Status.UNUSED,
            valid_to__gte=timezone.now()
        ).select_related('coupon')
        
        for uc in user_coupons:
            if uc.coupon.min_order_amount <= calculation['items_total']:
                available_coupons.append({
                    'id': uc.id,
                    'name': uc.coupon.name,
                    'type': uc.coupon.type,
                    'discount_type': uc.coupon.discount_type,
                    'discount_value': float(uc.coupon.discount_value),
                    'min_order_amount': float(uc.coupon.min_order_amount),
                    'valid_to': uc.valid_to
                })
        
        available_points = PointsService.get_available_points(request.user)
        points_rate = Decimal('0.01')
        
        return Response({
            'restaurant': {
                'id': restaurant.id,
                'name': restaurant.name,
                'logo': restaurant.logo.url if restaurant.logo else None
            },
            'items': item_details,
            'summary': {
                'total_amount': float(calculation['items_total']),
                'discount_amount': float(calculation['discount_amount']),
                'delivery_fee': float(calculation['delivery_fee']),
                'packaging_fee': float(calculation['packaging_fee']),
                'points_deduction': float(calculation['points_deduction']),
                'points_used': calculation['points_used'],
                'payable_amount': float(calculation['payable_amount'])
            },
            'available_coupons': available_coupons,
            'points_info': {
                'available_points': available_points,
                'points_rate': float(points_rate)
            },
            'member_discount': float(calculation['member_discount'])
        })


class MyOrdersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 20
        if page_size > 100:
            page_size = 100
        
        orders = Order.objects.filter(user=request.user).select_related(
            'restaurant', 'coupon'
        ).prefetch_related('items')
        
        if status_filter:
            status_map = {
                'pending': [Order.OrderStatus.PENDING],
                'processing': [
                    Order.OrderStatus.PAID, Order.OrderStatus.CONFIRMED, 
                    Order.OrderStatus.PREPARING, Order.OrderStatus.READY,
                    Order.OrderStatus.DELIVERING
                ],
                'completed': [Order.OrderStatus.COMPLETED],
                'cancelled': [Order.OrderStatus.CANCELLED, Order.OrderStatus.REFUNDED]
            }
            if status_filter in status_map:
                orders = orders.filter(status__in=status_map[status_filter])
        
        total = orders.count()
        start = (page - 1) * page_size
        end = start + page_size
        orders = orders.order_by('-created_at')[start:end]
        
        return Response({
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': OrderSerializer(orders, many=True).data
        })


class RestaurantOrdersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.user_type not in ['merchant', 'admin']:
            return Response({
                'error': 'PERMISSION_DENIED',
                'message': '权限不足'
            }, status=status.HTTP_403_FORBIDDEN)
        
        status_filter = request.query_params.get('status')
        restaurant_id = request.query_params.get('restaurant_id')
        
        if request.user.user_type == 'merchant':
            orders = Order.objects.filter(
                restaurant__owner=request.user
            ).select_related('restaurant', 'user', 'address')
        else:
            if restaurant_id:
                try:
                    restaurant_id_int = int(restaurant_id)
                    orders = Order.objects.filter(
                        restaurant_id=restaurant_id_int
                    ).select_related('restaurant', 'user', 'address')
                except (TypeError, ValueError):
                    orders = Order.objects.none()
            else:
                orders = Order.objects.select_related(
                    'restaurant', 'user', 'address'
                ).all()
        
        if status_filter:
            try:
                status_val = OrderStatusValidator.validate(status_filter)
                orders = orders.filter(status=status_val)
            except ValidationException:
                pass
        
        orders = orders.order_by('-created_at')[:500]
        
        return Response(OrderSerializer(orders, many=True).data)


class CancelOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        try:
            order_id = int(pk) if pk else None
        except (TypeError, ValueError):
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '无效的订单ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order = get_object_or_404(Order, pk=order_id, user=request.user)
        
        if order.status not in [Order.OrderStatus.PENDING, Order.OrderStatus.PAID]:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '该订单无法取消'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        cancel_reason = sanitize_string(
            request.data.get('reason', '用户主动取消'),
            max_length=200
        )
        
        order.status = Order.OrderStatus.CANCELLED
        order.cancelled_at = timezone.now()
        order.cancel_reason = cancel_reason
        order.cancelled_by = 'user'
        order.save(update_fields=['status', 'cancelled_at', 'cancel_reason', 'cancelled_by'])
        
        for item in order.items.all():
            if item.dish:
                try:
                    InventoryService.release_stock(item.dish.id, item.quantity)
                except Exception as e:
                    logger.error(
                        f'Failed to release stock for dish {item.dish.id} in order {order.order_no}: {e}'
                    )
        
        if order.coupon:
            try:
                user_coupon = UserCoupon.objects.get(
                    user=request.user,
                    coupon=order.coupon,
                    status__in=[UserCoupon.Status.USED, UserCoupon.Status.LOCKED]
                )
                user_coupon.status = UserCoupon.Status.UNUSED
                user_coupon.locked_at = None
                user_coupon.locked_order = None
                user_coupon.save(update_fields=['status', 'locked_at', 'locked_order'])
            except UserCoupon.DoesNotExist:
                pass
        
        if order.points_used > 0:
            PointsService.refund_points(request.user, order.points_used, order.order_no)
        
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            operator=request.user,
            operator_type='user',
            remark=f'用户取消订单：{cancel_reason}'
        )
        
        logger.info(f'Order cancelled: {order.order_no} by user {request.user.id}')
        
        return Response(OrderSerializer(order).data)


class ConfirmOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        try:
            order_id = int(pk) if pk else None
        except (TypeError, ValueError):
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '无效的订单ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order = get_object_or_404(Order, pk=order_id)
        
        if request.user.user_type == 'merchant':
            if order.restaurant.owner != request.user:
                return Response({
                    'error': 'PERMISSION_DENIED',
                    'message': '权限不足'
                }, status=status.HTTP_403_FORBIDDEN)
        elif request.user.user_type != 'admin':
            return Response({
                'error': 'PERMISSION_DENIED',
                'message': '权限不足'
            }, status=status.HTTP_403_FORBIDDEN)
        
        if order.status != Order.OrderStatus.PAID:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '只有已支付的订单才能确认'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order.status = Order.OrderStatus.CONFIRMED
        order.confirmed_at = timezone.now()
        order.save(update_fields=['status', 'confirmed_at'])
        
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            operator=request.user,
            operator_type='merchant',
            remark='商家已确认订单'
        )
        
        return Response(OrderSerializer(order).data)


class CompleteOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        try:
            order_id = int(pk) if pk else None
        except (TypeError, ValueError):
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '无效的订单ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order = get_object_or_404(Order, pk=order_id, user=request.user)
        
        if order.status != Order.OrderStatus.DELIVERING:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '该订单无法确认完成'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order.status = Order.OrderStatus.COMPLETED
        order.completed_at = timezone.now()
        order.save(update_fields=['status', 'completed_at'])
        
        points_earned = MemberService.calculate_points_earned(order.paid_amount, request.user)
        if points_earned > 0:
            PointsService.add_points(
                request.user, 
                points_earned, 
                order.order_no,
                f'订单{order.order_no}消费奖励'
            )
        
        try:
            member_profile = MemberProfile.objects.select_for_update().get(user=request.user)
            member_profile.order_count = F('order_count') + 1
            member_profile.total_spent = F('total_spent') + order.paid_amount
            member_profile.last_active = timezone.now()
            member_profile.save(update_fields=['order_count', 'total_spent', 'last_active'])
        except MemberProfile.DoesNotExist:
            pass
        
        restaurant = order.restaurant
        restaurant.order_count = F('order_count') + 1
        restaurant.save(update_fields=['order_count'])
        
        for item in order.items.all():
            if item.dish:
                item.dish.sales_count = F('sales_count') + item.quantity
                item.dish.save(update_fields=['sales_count'])
                
                try:
                    history, created = UserDishHistory.objects.get_or_create(
                        user=request.user,
                        dish=item.dish,
                        defaults={'restaurant': item.dish.restaurant}
                    )
                    history.order_count = F('order_count') + 1
                    history.last_ordered_at = timezone.now()
                    history.save(update_fields=['order_count', 'last_ordered_at'])
                except Exception as e:
                    logger.error(f'Failed to update dish history: {e}')
        
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            operator=request.user,
            operator_type='user',
            remark='用户确认收货，订单完成'
        )
        
        logger.info(f'Order completed: {order.order_no}')
        
        return Response(OrderSerializer(order).data)


class OrderTrackingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk=None):
        try:
            order_id = int(pk) if pk else None
        except (TypeError, ValueError):
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '无效的订单ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order = get_object_or_404(Order, pk=order_id)
        
        if request.user.user_type == 'customer' and order.user != request.user:
            return Response({
                'error': 'PERMISSION_DENIED',
                'message': '权限不足'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            tracking = DeliveryTracking.objects.select_related(
                'order', 'delivery_person'
            ).get(order=order)
            location_history = DeliveryLocationHistory.objects.filter(
                tracking=tracking
            ).order_by('-created_at')[:20]
        except DeliveryTracking.DoesNotExist:
            tracking = None
            location_history = []
        
        status_history = OrderStatusHistory.objects.filter(
            order=order
        ).select_related('operator').order_by('created_at')
        
        return Response({
            'order': OrderSerializer(order).data,
            'tracking': DeliveryTrackingSerializer(tracking).data if tracking else None,
            'location_history': DeliveryLocationHistorySerializer(location_history, many=True).data,
            'status_history': OrderStatusHistorySerializer(status_history, many=True).data
        })


class UpdateOrderStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        try:
            order_id = int(pk) if pk else None
        except (TypeError, ValueError):
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '无效的订单ID'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order = get_object_or_404(Order, pk=order_id)
        new_status = request.data.get('status')
        remark = sanitize_string(
            request.data.get('remark', ''),
            max_length=200
        )
        
        try:
            new_status = OrderStatusValidator.validate(new_status)
        except ValidationException as e:
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        valid_transitions = {
            Order.OrderStatus.PENDING: [Order.OrderStatus.PAID, Order.OrderStatus.CANCELLED],
            Order.OrderStatus.PAID: [Order.OrderStatus.CONFIRMED, Order.OrderStatus.CANCELLED],
            Order.OrderStatus.CONFIRMED: [Order.OrderStatus.PREPARING],
            Order.OrderStatus.PREPARING: [Order.OrderStatus.READY],
            Order.OrderStatus.READY: [Order.OrderStatus.DELIVERING],
            Order.OrderStatus.DELIVERING: [Order.OrderStatus.COMPLETED],
        }
        
        if order.status not in valid_transitions:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '订单状态不可变更'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if new_status not in valid_transitions[order.status]:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': f'无法从{order.get_status_display()}变更为{Order.OrderStatus(new_status).label}'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        order.status = new_status
        
        now = timezone.now()
        update_fields = ['status']
        
        if new_status == Order.OrderStatus.PAID:
            order.paid_at = now
            update_fields.append('paid_at')
        elif new_status == Order.OrderStatus.CONFIRMED:
            order.confirmed_at = now
            update_fields.append('confirmed_at')
        elif new_status == Order.OrderStatus.PREPARING:
            order.preparing_at = now
            update_fields.append('preparing_at')
        elif new_status == Order.OrderStatus.READY:
            order.ready_at = now
            update_fields.append('ready_at')
        elif new_status == Order.OrderStatus.DELIVERING:
            order.delivering_at = now
            update_fields.append('delivering_at')
        elif new_status == Order.OrderStatus.COMPLETED:
            order.completed_at = now
            update_fields.append('completed_at')
        elif new_status == Order.OrderStatus.CANCELLED:
            order.cancelled_at = now
            update_fields.append('cancelled_at')
        
        order.save(update_fields=update_fields)
        
        operator_type = 'system'
        if request.user.user_type == 'customer':
            operator_type = 'user'
        elif request.user.user_type == 'merchant':
            operator_type = 'merchant'
        elif request.user.user_type == 'delivery':
            operator_type = 'delivery'
        elif request.user.user_type == 'admin':
            operator_type = 'admin'
        
        OrderStatusHistory.objects.create(
            order=order,
            status=new_status,
            operator=request.user,
            operator_type=operator_type,
            remark=remark or f'状态变更为{Order.OrderStatus(new_status).label}'
        )
        
        return Response(OrderSerializer(order).data)


class CreateGroupBuyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = GroupBuyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        restaurant = data['restaurant']
        
        from datetime import timedelta
        expire_at = data.get('expire_at') or timezone.now() + timedelta(hours=24)
        
        min_people = data.get('min_people', 2)
        if min_people < 2:
            min_people = 2
        if min_people > 10:
            min_people = 10
        
        max_people = data.get('max_people', 10)
        if max_people < min_people:
            max_people = min_people
        if max_people > 50:
            max_people = 50
        
        group_buy = GroupBuy.objects.create(
            initiator=request.user,
            restaurant=restaurant,
            min_people=min_people,
            max_people=max_people,
            current_people=1,
            discount_rule=data.get('discount_rule', {}),
            expire_at=expire_at,
            status=GroupBuy.Status.PENDING
        )
        
        GroupBuyParticipant.objects.create(
            group_buy=group_buy,
            user=request.user,
            is_initiator=True
        )
        
        return Response(GroupBuySerializer(group_buy).data, status=status.HTTP_201_CREATED)


class JoinGroupBuyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, group_no=None):
        if not group_no:
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '缺少拼单号'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        group_buy = get_object_or_404(GroupBuy, group_no=group_no)
        
        if group_buy.status != GroupBuy.Status.PENDING:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '该拼单已结束'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if timezone.now() >= group_buy.expire_at:
            group_buy.status = GroupBuy.Status.FAILED
            group_buy.save(update_fields=['status'])
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '拼单已过期'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if GroupBuyParticipant.objects.filter(
            group_buy=group_buy, 
            user=request.user
        ).exists():
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '您已加入该拼单'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if group_buy.current_people >= group_buy.max_people:
            return Response({
                'error': 'BUSINESS_ERROR',
                'message': '拼单人数已满'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        GroupBuyParticipant.objects.create(
            group_buy=group_buy,
            user=request.user,
            is_initiator=False
        )
        
        group_buy.current_people = F('current_people') + 1
        
        if group_buy.current_people >= group_buy.min_people:
            group_buy.status = GroupBuy.Status.COMPLETED
        
        group_buy.save(update_fields=['current_people', 'status'])
        
        return Response(GroupBuySerializer(group_buy).data)


class SyncOfflineOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        offline_id = request.data.get('offline_id')
        order_data = request.data.get('order_data')
        
        if not offline_id or not order_data:
            return Response({
                'error': 'VALIDATION_ERROR',
                'message': '缺少必要参数'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            offline_order = OfflineOrder.objects.get(offline_id=offline_id)
            if offline_order.sync_status == OfflineOrder.SyncStatus.SUCCESS:
                return Response({
                    'synced': True,
                    'order_id': offline_order.synced_order_id,
                    'order_no': offline_order.synced_order.order_no
                })
        except OfflineOrder.DoesNotExist:
            offline_order = OfflineOrder.objects.create(
                offline_id=offline_id,
                user=request.user,
                order_data=order_data,
                sync_status=OfflineOrder.SyncStatus.SYNCING
            )
        
        try:
            order_dict = json.loads(order_data) if isinstance(order_data, str) else order_data
            
            restaurant_id = order_dict.get('restaurant_id')
            if not restaurant_id:
                raise ValidationException('缺少商家ID')
            
            restaurant = Restaurant.objects.get(id=restaurant_id)
            
            total_amount = Decimal(str(order_dict.get('total_amount', 0)))
            payable_amount = Decimal(str(order_dict.get('payable_amount', 0)))
            
            order = Order.objects.create(
                user=request.user,
                restaurant=restaurant,
                order_type=order_dict.get('order_type', Order.OrderType.DELIVERY),
                total_amount=total_amount,
                payable_amount=payable_amount,
                paid_amount=payable_amount,
                status=Order.OrderStatus.PAID,
                paid_at=timezone.now(),
                source=Order.OrderSource.WECHAT_MINI,
                customer_remark=sanitize_string(
                    order_dict.get('remark', ''),
                    max_length=200
                )
            )
            
            items = order_dict.get('items', [])
            for item in items:
                try:
                    dish_id = item.get('dish_id')
                    if dish_id:
                        dish = Dish.objects.get(id=dish_id)
                        OrderItem.objects.create(
                            order=order,
                            dish=dish,
                            dish_name=dish.name,
                            quantity=item.get('quantity', 1),
                            unit_price=Decimal(str(item.get('price', 0))),
                            subtotal=Decimal(str(item.get('subtotal', 0))),
                            selected_options=item.get('selected_options', [])
                        )
                except Dish.DoesNotExist:
                    pass
            
            offline_order.sync_status = OfflineOrder.SyncStatus.SUCCESS
            offline_order.synced_order = order
            offline_order.synced_at = timezone.now()
            offline_order.save(update_fields=['sync_status', 'synced_order', 'synced_at'])
            
            logger.info(f'Offline order synced: {offline_id} -> {order.order_no}')
            
            return Response({
                'synced': True,
                'order_id': order.id,
                'order_no': order.order_no
            })
            
        except Exception as e:
            offline_order.sync_status = OfflineOrder.SyncStatus.FAILED
            offline_order.sync_attempts = F('sync_attempts') + 1
            offline_order.last_sync_error = str(e)
            offline_order.save(update_fields=['sync_status', 'sync_attempts', 'last_sync_error'])
            
            logger.error(f'Offline order sync failed: {offline_id}', exc_info=True)
            
            return Response({
                'synced': False,
                'error': '同步失败，请稍后重试'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class BatchSyncOfflineOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        offline_orders = request.data.get('orders', [])
        results = []
        
        for offline_data in offline_orders:
            try:
                mock_request = type('MockRequest', (), {
                    'data': offline_data,
                    'user': request.user
                })()
                
                view = SyncOfflineOrderView()
                response = view.post(mock_request)
                results.append({
                    'offline_id': offline_data.get('offline_id'),
                    'success': response.status_code == status.HTTP_200_OK,
                    'data': response.data
                })
            except Exception as e:
                results.append({
                    'offline_id': offline_data.get('offline_id'),
                    'success': False,
                    'error': str(e)
                })
        
        return Response({
            'total': len(results),
            'success_count': sum(1 for r in results if r['success']),
            'results': results
        })
