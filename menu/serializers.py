from rest_framework import serializers
from .models import (
    MenuCategory, Dish, DishOptionGroup, DishOption, DishCombo,
    DishComboItem, InventoryAlert, DishRecommendation, UserDishHistory
)
from restaurant.serializers import RestaurantSerializer


class MenuCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MenuCategory
        fields = ['id', 'name', 'description', 'icon', 'sort_order', 
                  'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class DishOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DishOption
        fields = ['id', 'name', 'price_adjustment', 'stock', 
                  'is_default', 'sort_order', 'is_active']


class DishOptionGroupSerializer(serializers.ModelSerializer):
    options = DishOptionSerializer(many=True, read_only=True)
    selection_type_display = serializers.CharField(source='get_selection_type_display', read_only=True)

    class Meta:
        model = DishOptionGroup
        fields = ['id', 'name', 'selection_type', 'selection_type_display',
                  'min_selections', 'max_selections', 'is_required', 
                  'sort_order', 'is_active', 'options']


class DishSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    current_price = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    spice_level_display = serializers.CharField(source='get_spice_level_display', read_only=True)

    class Meta:
        model = Dish
        fields = ['id', 'restaurant', 'category', 'category_name', 'name', 
                  'description', 'image', 'images', 'price', 'special_price', 
                  'member_price', 'unit', 'stock', 'min_stock_threshold', 
                  'status', 'status_display', 'is_featured', 'is_new', 
                  'is_spicy', 'spice_level', 'spice_level_display', 'tags', 
                  'ingredients', 'allergens', 'calories', 'preparation_time',
                  'sales_count', 'rating', 'review_count', 'sort_order',
                  'current_price', 'is_low_stock', 'created_at', 'updated_at']
        read_only_fields = ['id', 'sales_count', 'rating', 'review_count', 
                           'created_at', 'updated_at']

    def get_current_price(self, obj):
        return float(obj.current_price)

    def get_is_low_stock(self, obj):
        return obj.is_low_stock


class DishDetailSerializer(DishSerializer):
    option_groups = DishOptionGroupSerializer(many=True, read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)

    class Meta(DishSerializer.Meta):
        fields = DishSerializer.Meta.fields + ['option_groups', 'restaurant_name']


class DishComboItemSerializer(serializers.ModelSerializer):
    dish_name = serializers.CharField(source='dish.name', read_only=True)
    dish_image = serializers.ImageField(source='dish.image', read_only=True)

    class Meta:
        model = DishComboItem
        fields = ['id', 'dish', 'dish_name', 'dish_image', 'quantity', 'sort_order']


class DishComboSerializer(serializers.ModelSerializer):
    items = DishComboItemSerializer(many=True, read_only=True)
    discount_percentage = serializers.SerializerMethodField()

    class Meta:
        model = DishCombo
        fields = ['id', 'name', 'description', 'image', 'price', 
                  'original_price', 'is_active', 'sort_order', 
                  'sales_count', 'rating', 'items', 'discount_percentage',
                  'created_at', 'updated_at']

    def get_discount_percentage(self, obj):
        if obj.original_price and obj.original_price > 0:
            return round((1 - obj.price / obj.original_price) * 100, 1)
        return 0


class InventoryAlertSerializer(serializers.ModelSerializer):
    dish_name = serializers.CharField(source='dish.name', read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = InventoryAlert
        fields = ['id', 'dish', 'dish_name', 'restaurant', 'restaurant_name',
                  'alert_type', 'alert_type_display', 'current_stock', 
                  'threshold', 'status', 'status_display', 'acknowledged_by',
                  'acknowledged_at', 'resolved_at', 'created_at']


class DishRecommendationSerializer(serializers.ModelSerializer):
    dish = DishSerializer(read_only=True)
    recommendation_type_display = serializers.CharField(source='get_recommendation_type_display', read_only=True)

    class Meta:
        model = DishRecommendation
        fields = ['id', 'dish', 'recommendation_type', 'recommendation_type_display',
                  'score', 'reason', 'is_shown', 'clicked', 'created_at']


class UserDishHistorySerializer(serializers.ModelSerializer):
    dish = DishSerializer(read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)

    class Meta:
        model = UserDishHistory
        fields = ['id', 'dish', 'restaurant_name', 'order_count', 
                  'last_ordered_at', 'rating', 'is_favorite', 'preferences',
                  'created_at', 'updated_at']
