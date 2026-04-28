from rest_framework import serializers
from django.utils import timezone
from decimal import Decimal

from .models import (
    Order, OrderItem, OrderStatusHistory, DeliveryTracking,
    DeliveryLocationHistory, GroupBuy, GroupBuyParticipant, OfflineOrder
)
from user.serializers import UserSerializer, UserAddressSerializer
from restaurant.serializers import RestaurantSerializer
from menu.serializers import DishSerializer


class OrderItemSerializer(serializers.ModelSerializer):
    dish_name = serializers.CharField(read_only=True)
    dish_image_url = serializers.URLField(read_only=True)

    class Meta:
        model = OrderItem
        fields = ['id', 'dish', 'dish_name', 'dish_image_url', 'quantity',
                  'unit_price', 'subtotal', 'selected_options', 'customer_remark',
                  'is_cooked', 'cooked_at']
        read_only_fields = ['id', 'dish_name', 'dish_image_url', 'unit_price', 
                           'subtotal', 'is_cooked', 'cooked_at']


class OrderItemCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ['dish', 'quantity', 'selected_options', 'customer_remark']


class OrderSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    restaurant = RestaurantSerializer(read_only=True)
    address = UserAddressSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    order_type_display = serializers.CharField(source='get_order_type_display', read_only=True)
    source_display = serializers.CharField(source='get_source_display', read_only=True)

    class Meta:
        model = Order
        fields = ['id', 'order_no', 'user', 'restaurant', 'order_type', 
                  'order_type_display', 'status', 'status_display', 'source',
                  'source_display', 'is_reservation', 'reservation_time', 
                  'is_group_buy', 'group_buy_id', 'address', 'address_detail',
                  'contact_name', 'contact_phone', 'table_no', 'total_amount',
                  'discount_amount', 'delivery_fee', 'packaging_fee', 
                  'payable_amount', 'paid_amount', 'coupon', 'points_used',
                  'points_deduction', 'customer_remark', 'merchant_remark',
                  'is_rated', 'estimated_delivery_time', 'actual_delivery_time',
                  'paid_at', 'confirmed_at', 'preparing_at', 'ready_at',
                  'delivering_at', 'completed_at', 'cancelled_at', 'cancel_reason',
                  'cancelled_by', 'items', 'created_at', 'updated_at']
        read_only_fields = ['id', 'order_no', 'user', 'restaurant', 'status',
                           'total_amount', 'discount_amount', 'payable_amount',
                           'paid_amount', 'is_rated', 'paid_at', 'confirmed_at',
                           'preparing_at', 'ready_at', 'delivering_at', 'completed_at',
                           'cancelled_at', 'created_at', 'updated_at']


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemCreateSerializer(many=True)
    coupon_id = serializers.IntegerField(required=False)
    use_points = serializers.BooleanField(default=False)

    class Meta:
        model = Order
        fields = ['restaurant', 'order_type', 'is_reservation', 'reservation_time',
                  'is_group_buy', 'group_buy_id', 'address', 'contact_name',
                  'contact_phone', 'table_no', 'delivery_fee', 'packaging_fee',
                  'customer_remark', 'items', 'coupon_id', 'use_points']

    def validate(self, data):
        from menu.models import Dish
        
        items = data.get('items', [])
        if not items:
            raise serializers.ValidationError('请选择至少一个商品')
        
        for item in items:
            try:
                dish = Dish.objects.get(id=item['dish'].id)
                if dish.status != Dish.Status.AVAILABLE:
                    raise serializers.ValidationError(f'菜品 {dish.name} 已下架')
                if dish.stock < item.get('quantity', 1):
                    raise serializers.ValidationError(f'菜品 {dish.name} 库存不足')
            except Dish.DoesNotExist:
                raise serializers.ValidationError('菜品不存在')
        
        return data


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = OrderStatusHistory
        fields = ['id', 'order', 'status', 'status_display', 'operator', 
                  'operator_type', 'remark', 'created_at']


class DeliveryTrackingSerializer(serializers.ModelSerializer):
    delivery_person = UserSerializer(read_only=True)

    class Meta:
        model = DeliveryTracking
        fields = ['id', 'order', 'delivery_person', 'current_latitude', 
                  'current_longitude', 'estimated_arrival_time', 'distance_remaining',
                  'pickup_at', 'delivered_at', 'created_at', 'updated_at']


class DeliveryLocationHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryLocationHistory
        fields = ['id', 'tracking', 'latitude', 'longitude', 'created_at']


class GroupBuyParticipantSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = GroupBuyParticipant
        fields = ['id', 'group_buy', 'user', 'order', 'is_initiator', 
                  'joined_at', 'created_at']


class GroupBuySerializer(serializers.ModelSerializer):
    initiator = UserSerializer(read_only=True)
    restaurant = RestaurantSerializer(read_only=True)
    participants = GroupBuyParticipantSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    remaining_people = serializers.SerializerMethodField()
    progress_percentage = serializers.SerializerMethodField()

    class Meta:
        model = GroupBuy
        fields = ['id', 'group_no', 'initiator', 'restaurant', 'min_people',
                  'max_people', 'current_people', 'remaining_people', 'progress_percentage',
                  'discount_rule', 'expire_at', 'status', 'status_display',
                  'share_url', 'share_qr_code', 'participants', 'created_at', 'updated_at']

    def get_remaining_people(self, obj):
        return max(0, obj.min_people - obj.current_people)

    def get_progress_percentage(self, obj):
        if obj.max_people == 0:
            return 0
        return round(obj.current_people / obj.max_people * 100, 2)


class GroupBuyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = GroupBuy
        fields = ['restaurant', 'min_people', 'max_people', 'discount_rule', 'expire_at']


class OfflineOrderSerializer(serializers.ModelSerializer):
    sync_status_display = serializers.CharField(source='get_sync_status_display', read_only=True)

    class Meta:
        model = OfflineOrder
        fields = ['id', 'offline_id', 'user', 'restaurant', 'order_data',
                  'sync_status', 'sync_status_display', 'sync_attempts', 
                  'last_sync_error', 'synced_order', 'synced_at', 
                  'created_at', 'updated_at']


class OrderPreviewSerializer(serializers.Serializer):
    restaurant_id = serializers.IntegerField()
    order_type = serializers.ChoiceField(choices=Order.OrderType.choices)
    address_id = serializers.IntegerField(required=False)
    items = OrderItemCreateSerializer(many=True)
    coupon_id = serializers.IntegerField(required=False)
    use_points = serializers.BooleanField(default=False)
