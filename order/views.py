from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction, DatabaseError
from django.db.models import Q
from decimal import Decimal
import uuid
import json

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
from user.models import MemberProfile, PointTransaction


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
            return Order.objects.filter(user=user)
        elif user.user_type == 'merchant':
            return Order.objects.filter(restaurant__owner=user)
        elif user.user_type == 'admin':
            return Order.objects.all()
        return Order.objects.none()


class OrderItemViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderItemSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.user_type == 'customer':
            return OrderItem.objects.filter(order__user=user)
        elif user.user_type == 'merchant':
            return OrderItem.objects.filter(order__restaurant__owner=user)
        elif user.user_type == 'admin':
            return OrderItem.objects.all()
        return OrderItem.objects.none()


class OrderStatusHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderStatusHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        order_id = self.request.query_params.get('order_id')
        if order_id:
            return OrderStatusHistory.objects.filter(order_id=order_id)
        return OrderStatusHistory.objects.none()


class DeliveryTrackingViewSet(viewsets.ModelViewSet):
    serializer_class = DeliveryTrackingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        
        if user.user_type == 'customer':
            return DeliveryTracking.objects.filter(order__user=user)
        elif user.user_type in ['merchant', 'delivery']:
            return DeliveryTracking.objects.filter(delivery_person=user)
        elif user.user_type == 'admin':
            return DeliveryTracking.objects.all()
        return DeliveryTracking.objects.none()


class DeliveryLocationHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DeliveryLocationHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        tracking_id = self.request.query_params.get('tracking_id')
        if tracking_id:
            return DeliveryLocationHistory.objects.filter(tracking_id=tracking_id)
        return DeliveryLocationHistory.objects.none()


class GroupBuyViewSet(viewsets.ModelViewSet):
    serializer_class = GroupBuySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return GroupBuy.objects.filter(status=GroupBuy.Status.PENDING)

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
            return GroupBuyParticipant.objects.filter(group_buy_id=group_buy_id)
        return GroupBuyParticipant.objects.filter(user=self.request.user)


class OfflineOrderViewSet(viewsets.ModelViewSet):
    serializer_class = OfflineOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return OfflineOrder.objects.filter(user=self.request.user)


class CreateOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = request.user
        data = serializer.validated_data
        restaurant = data['restaurant']
        items = data.pop('items')
        coupon_id = data.pop('coupon_id', None)
        use_points = data.pop('use_points', False)
        
        total_amount = Decimal('0')
        order_items = []
        
        for item_data in items:
            dish = item_data['dish']
            quantity = item_data['quantity']
            
            price = dish.current_price
            
            selected_options = item_data.get('selected_options', [])
            for option in selected_options:
                if option.get('price_adjustment'):
                    price += Decimal(str(option.get('price_adjustment', 0)))
            
            subtotal = price * quantity
            total_amount += subtotal
            
            order_items.append({
                'dish': dish,
                'dish_name': dish.name,
                'quantity': quantity,
                'unit_price': price,
                'subtotal': subtotal,
                'selected_options': selected_options,
                'customer_remark': item_data.get('customer_remark', '')
            })
        
        discount_amount = Decimal('0')
        points_deduction = Decimal('0')
        points_used = 0
        used_coupon = None
        
        if coupon_id:
            try:
                user_coupon = UserCoupon.objects.get(
                    id=coupon_id,
                    user=user,
                    status=UserCoupon.Status.UNUSED
                )
                coupon = user_coupon.coupon
                
                if total_amount >= coupon.min_order_amount:
                    if coupon.discount_type == Coupon.DiscountType.PERCENTAGE:
                        discount_amount = total_amount * (1 - coupon.discount_value / 100)
                        if coupon.max_discount and discount_amount > coupon.max_discount:
                            discount_amount = coupon.max_discount
                    else:
                        discount_amount = coupon.discount_value
                    
                    if discount_amount > total_amount:
                        discount_amount = total_amount
                    
                    used_coupon = user_coupon
            except UserCoupon.DoesNotExist:
                pass
        
        if use_points:
            try:
                member_profile = MemberProfile.objects.get(user=user)
                if member_profile.available_points > 0:
                    points_rate = Decimal('0.01')
                    max_points_deduction = total_amount - discount_amount
                    points_used = min(
                        member_profile.available_points,
                        int(max_points_deduction / points_rate)
                    )
                    points_deduction = Decimal(points_used) * points_rate
            except MemberProfile.DoesNotExist:
                pass
        
        delivery_fee = data.get('delivery_fee', Decimal('0'))
        packaging_fee = data.get('packaging_fee', Decimal('0'))
        
        payable_amount = total_amount - discount_amount - points_deduction + delivery_fee + packaging_fee
        if payable_amount < 0:
            payable_amount = Decimal('0')
        
        address = data.get('address')
        address_detail = ''
        if address:
            address_detail = f'{address.province}{address.city}{address.district}{address.address}'
        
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
                contact_name=data.get('contact_name', ''),
                contact_phone=data.get('contact_phone', user.phone),
                table_no=data.get('table_no'),
                total_amount=total_amount,
                discount_amount=discount_amount,
                delivery_fee=delivery_fee,
                packaging_fee=packaging_fee,
                payable_amount=payable_amount,
                paid_amount=Decimal('0'),
                coupon=used_coupon.coupon if used_coupon else None,
                points_used=points_used,
                points_deduction=points_deduction,
                customer_remark=data.get('customer_remark', ''),
                source=Order.OrderSource.WECHAT_MINI
            )
            
            for item_data in order_items:
                dish = item_data['dish']
                OrderItem.objects.create(
                    order=order,
                    dish=dish,
                    dish_name=item_data['dish_name'],
                    quantity=item_data['quantity'],
                    unit_price=item_data['unit_price'],
                    subtotal=item_data['subtotal'],
                    selected_options=item_data['selected_options'],
                    customer_remark=item_data['customer_remark']
                )
                
                dish.stock -= item_data['quantity']
                dish.save()
            
            if used_coupon:
                used_coupon.status = UserCoupon.Status.LOCKED
                used_coupon.locked_at = timezone.now()
                used_coupon.locked_order = order
                used_coupon.save()
            
            if points_used > 0:
                member_profile = MemberProfile.objects.get(user=user)
                member_profile.available_points -= points_used
                member_profile.save()
                
                PointTransaction.objects.create(
                    user=user,
                    points=-points_used,
                    type=PointTransaction.TransactionType.CONSUME,
                    reason=f'订单{order.order_no}积分抵扣',
                    order_no=order.order_no
                )
            
            OrderStatusHistory.objects.create(
                order=order,
                status=order.status,
                operator_type='system',
                remark='订单已创建'
            )
        
        return Response({
            'order_no': order.order_no,
            'order_id': order.id,
            'payable_amount': float(payable_amount),
            'total_amount': float(total_amount),
            'discount_amount': float(discount_amount),
            'delivery_fee': float(delivery_fee),
            'packaging_fee': float(packaging_fee),
            'points_deduction': float(points_deduction),
            'points_used': points_used
        }, status=status.HTTP_201_CREATED)


class OrderPreviewView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = OrderPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        restaurant = get_object_or_404(Restaurant, id=data['restaurant_id'])
        items = data['items']
        coupon_id = data.get('coupon_id')
        use_points = data.get('use_points', False)
        
        total_amount = Decimal('0')
        item_details = []
        
        for item_data in items:
            dish = get_object_or_404(Dish, id=item_data['dish'].id)
            quantity = item_data['quantity']
            
            price = dish.current_price
            
            selected_options = item_data.get('selected_options', [])
            for option in selected_options:
                if option.get('price_adjustment'):
                    price += Decimal(str(option.get('price_adjustment', 0)))
            
            subtotal = price * quantity
            total_amount += subtotal
            
            item_details.append({
                'dish_id': dish.id,
                'dish_name': dish.name,
                'dish_image': dish.image.url if dish.image else None,
                'quantity': quantity,
                'unit_price': float(price),
                'subtotal': float(subtotal),
                'selected_options': selected_options
            })
        
        discount_amount = Decimal('0')
        points_deduction = Decimal('0')
        points_used = 0
        
        delivery_fee = restaurant.delivery_fee
        if data['order_type'] == Order.OrderType.DELIVERY:
            if total_amount >= restaurant.free_delivery_threshold:
                delivery_fee = Decimal('0')
        
        packaging_fee = Decimal('2')
        
        available_coupons = []
        if coupon_id:
            try:
                user_coupon = UserCoupon.objects.get(
                    id=coupon_id,
                    user=request.user,
                    status=UserCoupon.Status.UNUSED
                )
                coupon = user_coupon.coupon
                
                if total_amount >= coupon.min_order_amount:
                    if coupon.discount_type == Coupon.DiscountType.PERCENTAGE:
                        discount_amount = total_amount * (1 - coupon.discount_value / 100)
                        if coupon.max_discount and discount_amount > coupon.max_discount:
                            discount_amount = coupon.max_discount
                    else:
                        discount_amount = coupon.discount_value
                    
                    if discount_amount > total_amount:
                        discount_amount = total_amount
            except UserCoupon.DoesNotExist:
                pass
        
        user_coupons = UserCoupon.objects.filter(
            user=request.user,
            status=UserCoupon.Status.UNUSED,
            valid_to__gte=timezone.now()
        )
        for uc in user_coupons:
            if uc.coupon.min_order_amount <= total_amount:
                available_coupons.append({
                    'id': uc.id,
                    'name': uc.coupon.name,
                    'type': uc.coupon.type,
                    'discount_type': uc.coupon.discount_type,
                    'discount_value': float(uc.coupon.discount_value),
                    'min_order_amount': float(uc.coupon.min_order_amount),
                    'valid_to': uc.valid_to
                })
        
        available_points = 0
        points_rate = Decimal('0.01')
        try:
            member_profile = MemberProfile.objects.get(user=request.user)
            available_points = member_profile.available_points
            
            if use_points and available_points > 0:
                max_points_deduction = total_amount - discount_amount
                points_used = min(
                    available_points,
                    int(max_points_deduction / points_rate)
                )
                points_deduction = Decimal(points_used) * points_rate
        except MemberProfile.DoesNotExist:
            pass
        
        payable_amount = total_amount - discount_amount - points_deduction + delivery_fee + packaging_fee
        if payable_amount < 0:
            payable_amount = Decimal('0')
        
        return Response({
            'restaurant': {
                'id': restaurant.id,
                'name': restaurant.name,
                'logo': restaurant.logo.url if restaurant.logo else None
            },
            'items': item_details,
            'summary': {
                'total_amount': float(total_amount),
                'discount_amount': float(discount_amount),
                'delivery_fee': float(delivery_fee),
                'packaging_fee': float(packaging_fee),
                'points_deduction': float(points_deduction),
                'points_used': points_used,
                'payable_amount': float(payable_amount)
            },
            'available_coupons': available_coupons,
            'points_info': {
                'available_points': available_points,
                'points_rate': float(points_rate)
            }
        })


class MyOrdersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        
        orders = Order.objects.filter(user=request.user)
        
        if status_filter:
            status_map = {
                'pending': [Order.OrderStatus.PENDING],
                'processing': [Order.OrderStatus.PAID, Order.OrderStatus.CONFIRMED, 
                              Order.OrderStatus.PREPARING, Order.OrderStatus.READY,
                              Order.OrderStatus.DELIVERING],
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
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        
        status_filter = request.query_params.get('status')
        restaurant_id = request.query_params.get('restaurant_id')
        
        if request.user.user_type == 'merchant':
            orders = Order.objects.filter(restaurant__owner=request.user)
        else:
            if restaurant_id:
                orders = Order.objects.filter(restaurant_id=restaurant_id)
            else:
                orders = Order.objects.all()
        
        if status_filter:
            orders = orders.filter(status=status_filter)
        
        orders = orders.order_by('-created_at')
        
        return Response(OrderSerializer(orders, many=True).data)


class CancelOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        order = get_object_or_404(Order, pk=pk, user=request.user)
        
        if order.status not in [Order.OrderStatus.PENDING, Order.OrderStatus.PAID]:
            return Response({'error': '该订单无法取消'}, status=status.HTTP_400_BAD_REQUEST)
        
        cancel_reason = request.data.get('reason', '用户主动取消')
        
        order.status = Order.OrderStatus.CANCELLED
        order.cancelled_at = timezone.now()
        order.cancel_reason = cancel_reason
        order.cancelled_by = 'user'
        order.save()
        
        for item in order.items.all():
            if item.dish:
                item.dish.stock += item.quantity
                item.dish.status = Dish.Status.AVAILABLE
                item.dish.save()
        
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
                user_coupon.save()
            except UserCoupon.DoesNotExist:
                pass
        
        if order.points_used > 0:
            try:
                member_profile = MemberProfile.objects.get(user=request.user)
                member_profile.available_points += order.points_used
                member_profile.save()
                
                PointTransaction.objects.create(
                    user=request.user,
                    points=order.points_used,
                    type=PointTransaction.TransactionType.ADJUST,
                    reason=f'订单{order.order_no}取消，积分返还',
                    order_no=order.order_no
                )
            except MemberProfile.DoesNotExist:
                pass
        
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            operator=request.user,
            operator_type='user',
            remark=f'用户取消订单：{cancel_reason}'
        )
        
        return Response(OrderSerializer(order).data)


class ConfirmOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        order = get_object_or_404(Order, pk=pk)
        
        if request.user.user_type == 'merchant':
            if order.restaurant.owner != request.user:
                return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        elif request.user.user_type != 'admin':
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        
        if order.status != Order.OrderStatus.PAID:
            return Response({'error': '只有已支付的订单才能确认'}, status=status.HTTP_400_BAD_REQUEST)
        
        order.status = Order.OrderStatus.CONFIRMED
        order.confirmed_at = timezone.now()
        order.save()
        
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
        order = get_object_or_404(Order, pk=pk, user=request.user)
        
        if order.status != Order.OrderStatus.DELIVERING:
            return Response({'error': '该订单无法确认完成'}, status=status.HTTP_400_BAD_REQUEST)
        
        order.status = Order.OrderStatus.COMPLETED
        order.completed_at = timezone.now()
        order.save()
        
        points_earned = int(order.paid_amount)
        try:
            member_profile = MemberProfile.objects.get(user=request.user)
            member_profile.add_points(points_earned, f'订单{order.order_no}消费奖励')
            
            member_profile.order_count += 1
            member_profile.total_spent += order.paid_amount
            member_profile.last_active = timezone.now()
            member_profile.save()
        except MemberProfile.DoesNotExist:
            pass
        
        restaurant = order.restaurant
        restaurant.order_count += 1
        restaurant.save()
        
        for item in order.items.all():
            if item.dish:
                item.dish.sales_count += item.quantity
                item.dish.save()
                
                from user.models import UserDishHistory
                history, created = UserDishHistory.objects.get_or_create(
                    user=request.user,
                    dish=item.dish,
                    defaults={'restaurant': item.dish.restaurant}
                )
                history.order_count += 1
                history.last_ordered_at = timezone.now()
                history.save()
        
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            operator=request.user,
            operator_type='user',
            remark='用户确认收货，订单完成'
        )
        
        return Response(OrderSerializer(order).data)


class OrderTrackingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk=None):
        order = get_object_or_404(Order, pk=pk)
        
        if request.user.user_type == 'customer' and order.user != request.user:
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            tracking = DeliveryTracking.objects.get(order=order)
            location_history = DeliveryLocationHistory.objects.filter(
                tracking=tracking
            ).order_by('-created_at')[:20]
        except DeliveryTracking.DoesNotExist:
            tracking = None
            location_history = []
        
        status_history = OrderStatusHistory.objects.filter(
            order=order
        ).order_by('created_at')
        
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
        order = get_object_or_404(Order, pk=pk)
        new_status = request.data.get('status')
        remark = request.data.get('remark', '')
        
        valid_transitions = {
            Order.OrderStatus.PENDING: [Order.OrderStatus.PAID, Order.OrderStatus.CANCELLED],
            Order.OrderStatus.PAID: [Order.OrderStatus.CONFIRMED, Order.OrderStatus.CANCELLED],
            Order.OrderStatus.CONFIRMED: [Order.OrderStatus.PREPARING],
            Order.OrderStatus.PREPARING: [Order.OrderStatus.READY],
            Order.OrderStatus.READY: [Order.OrderStatus.DELIVERING],
            Order.OrderStatus.DELIVERING: [Order.OrderStatus.COMPLETED],
        }
        
        if order.status not in valid_transitions:
            return Response({'error': '订单状态不可变更'}, status=status.HTTP_400_BAD_REQUEST)
        
        if new_status not in valid_transitions[order.status]:
            return Response({'error': f'无法从{order.get_status_display()}变更为{Order.OrderStatus(new_status).label}'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        order.status = new_status
        
        now = timezone.now()
        if new_status == Order.OrderStatus.PAID:
            order.paid_at = now
        elif new_status == Order.OrderStatus.CONFIRMED:
            order.confirmed_at = now
        elif new_status == Order.OrderStatus.PREPARING:
            order.preparing_at = now
        elif new_status == Order.OrderStatus.READY:
            order.ready_at = now
        elif new_status == Order.OrderStatus.DELIVERING:
            order.delivering_at = now
        elif new_status == Order.OrderStatus.COMPLETED:
            order.completed_at = now
        elif new_status == Order.OrderStatus.CANCELLED:
            order.cancelled_at = now
        
        order.save()
        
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
        
        group_buy = GroupBuy.objects.create(
            initiator=request.user,
            restaurant=restaurant,
            min_people=data.get('min_people', 2),
            max_people=data.get('max_people', 10),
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
        group_buy = get_object_or_404(GroupBuy, group_no=group_no)
        
        if group_buy.status != GroupBuy.Status.PENDING:
            return Response({'error': '该拼单已结束'}, status=status.HTTP_400_BAD_REQUEST)
        
        if timezone.now() >= group_buy.expire_at:
            group_buy.status = GroupBuy.Status.FAILED
            group_buy.save()
            return Response({'error': '拼单已过期'}, status=status.HTTP_400_BAD_REQUEST)
        
        if GroupBuyParticipant.objects.filter(group_buy=group_buy, user=request.user).exists():
            return Response({'error': '您已加入该拼单'}, status=status.HTTP_400_BAD_REQUEST)
        
        if group_buy.current_people >= group_buy.max_people:
            return Response({'error': '拼单人数已满'}, status=status.HTTP_400_BAD_REQUEST)
        
        GroupBuyParticipant.objects.create(
            group_buy=group_buy,
            user=request.user,
            is_initiator=False
        )
        
        group_buy.current_people += 1
        
        if group_buy.current_people >= group_buy.min_people:
            group_buy.status = GroupBuy.Status.COMPLETED
        
        group_buy.save()
        
        return Response(GroupBuySerializer(group_buy).data)


class SyncOfflineOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        offline_id = request.data.get('offline_id')
        order_data = request.data.get('order_data')
        
        if not offline_id or not order_data:
            return Response({'error': '缺少必要参数'}, status=status.HTTP_400_BAD_REQUEST)
        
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
                customer_remark=order_dict.get('remark', '')
            )
            
            items = order_dict.get('items', [])
            for item in items:
                try:
                    dish = Dish.objects.get(id=item.get('dish_id'))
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
            offline_order.save()
            
            return Response({
                'synced': True,
                'order_id': order.id,
                'order_no': order.order_no
            })
            
        except Exception as e:
            offline_order.sync_status = OfflineOrder.SyncStatus.FAILED
            offline_order.sync_attempts += 1
            offline_order.last_sync_error = str(e)
            offline_order.save()
            
            return Response({
                'synced': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class BatchSyncOfflineOrderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        offline_orders = request.data.get('orders', [])
        results = []
        
        for offline_data in offline_orders:
            try:
                response = SyncOfflineOrderView().post(request)
                results.append({
                    'offline_id': offline_data.get('offline_id'),
                    'success': True,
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
