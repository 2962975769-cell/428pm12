from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    User, UserAddress, MemberLevel, MemberProfile, PointTransaction,
    UserPreference, Review, ReviewLike, SocialShare
)
from payment.models import UserBalance
import re

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'phone', 'email', 'nickname', 'avatar', 'gender', 
                  'birthday', 'user_type', 'openid', 'is_active', 'created_at']
        read_only_fields = ['id', 'user_type', 'openid', 'is_active', 'created_at']


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['phone', 'password', 'confirm_password', 'nickname']

    def validate_phone(self, value):
        if not re.match(r'^1[3-9]\d{9}$', value):
            raise serializers.ValidationError('请输入有效的手机号')
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError('该手机号已注册')
        return value

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError('两次输入的密码不一致')
        return data

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        user = User.objects.create_user(
            phone=validated_data['phone'],
            password=validated_data['password'],
            nickname=validated_data.get('nickname', '')
        )
        MemberProfile.objects.create(
            user=user,
            level=MemberLevel.objects.filter(is_active=True).order_by('level').first()
        )
        UserBalance.objects.create(user=user)
        return user


class UserAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAddress
        fields = ['id', 'name', 'phone', 'province', 'city', 'district', 
                  'address', 'latitude', 'longitude', 'tag', 'is_default', 
                  'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def create(self, validated_data):
        user = self.context['request'].user
        if validated_data.get('is_default'):
            UserAddress.objects.filter(user=user, is_default=True).update(is_default=False)
        return UserAddress.objects.create(user=user, **validated_data)

    def update(self, instance, validated_data):
        user = self.context['request'].user
        if validated_data.get('is_default'):
            UserAddress.objects.filter(user=user, is_default=True).exclude(pk=instance.pk).update(is_default=False)
        return super().update(instance, validated_data)


class MemberLevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberLevel
        fields = ['id', 'name', 'level', 'min_points', 'discount', 
                  'description', 'icon', 'benefits', 'is_active']


class MemberProfileSerializer(serializers.ModelSerializer):
    level = MemberLevelSerializer(read_only=True)
    next_level = serializers.SerializerMethodField()
    progress_percentage = serializers.SerializerMethodField()

    class Meta:
        model = MemberProfile
        fields = ['id', 'level', 'total_points', 'available_points', 
                  'total_spent', 'order_count', 'join_date', 'last_active',
                  'preferences', 'next_level', 'progress_percentage']

    def get_next_level(self, obj):
        next_level = MemberLevel.objects.filter(
            level__gt=obj.level.level,
            is_active=True
        ).order_by('level').first()
        if next_level:
            return MemberLevelSerializer(next_level).data
        return None

    def get_progress_percentage(self, obj):
        next_level = MemberLevel.objects.filter(
            level__gt=obj.level.level,
            is_active=True
        ).order_by('level').first()
        if not next_level:
            return 100
        current_points = obj.total_points
        min_points = obj.level.min_points
        next_min_points = next_level.min_points
        if next_min_points == min_points:
            return 100
        progress = min(100, (current_points - min_points) / (next_min_points - min_points) * 100)
        return round(progress, 2)


class PointTransactionSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = PointTransaction
        fields = ['id', 'points', 'type', 'type_display', 'reason', 
                  'order_no', 'expired_at', 'created_at']


class UserPreferenceSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = UserPreference
        fields = ['id', 'type', 'type_display', 'value', 'weight', 
                  'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class ReviewSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    overall_rating_display = serializers.CharField(source='get_overall_rating_display', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'user', 'order', 'restaurant', 'overall_rating', 
                  'overall_rating_display', 'taste_rating', 'service_rating', 
                  'delivery_rating', 'content', 'images', 'is_anonymous', 
                  'reply_content', 'reply_at', 'likes_count', 'created_at', 
                  'updated_at']
        read_only_fields = ['id', 'user', 'restaurant', 'likes_count', 
                           'reply_content', 'reply_at', 'created_at', 'updated_at']

    def validate(self, data):
        if not data.get('overall_rating'):
            raise serializers.ValidationError('请提供整体评分')
        return data


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ['order', 'overall_rating', 'taste_rating', 'service_rating',
                  'delivery_rating', 'content', 'images', 'is_anonymous']

    def validate_order(self, value):
        user = self.context['request'].user
        if value.user != user:
            raise serializers.ValidationError('您没有权限评价此订单')
        if value.status != 'completed':
            raise serializers.ValidationError('只有已完成的订单才能评价')
        if hasattr(value, 'review'):
            raise serializers.ValidationError('该订单已评价')
        return value

    def create(self, validated_data):
        order = validated_data['order']
        review = Review.objects.create(
            user=self.context['request'].user,
            restaurant=order.restaurant,
            **validated_data
        )
        return review


class SocialShareSerializer(serializers.ModelSerializer):
    platform_display = serializers.CharField(source='get_platform_display', read_only=True)

    class Meta:
        model = SocialShare
        fields = ['id', 'platform', 'platform_display', 'share_type', 'target_id',
                  'share_content', 'share_image', 'share_url', 'views_count',
                  'clicks_count', 'conversions_count', 'created_at']
        read_only_fields = ['id', 'views_count', 'clicks_count', 'conversions_count', 'created_at']


class PhoneLoginSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11)
    code = serializers.CharField(max_length=6, required=False)
    password = serializers.CharField(write_only=True, required=False)

    def validate_phone(self, value):
        if not re.match(r'^1[3-9]\d{9}$', value):
            raise serializers.ValidationError('请输入有效的手机号')
        return value


class WeChatLoginSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=100)
    encrypted_data = serializers.CharField(required=False)
    iv = serializers.CharField(required=False)
