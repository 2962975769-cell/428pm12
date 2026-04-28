from django.db import models
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple, Any
from django.conf import settings
import logging

from user.models import User, MemberProfile, MemberLevel, PointTransaction
from order.models import Order, OrderItem
from marketing.models import Coupon, UserCoupon
from menu.models import Dish
from utils.exceptions import (
    ValidationException, InventoryException, PointsException,
    BusinessException
)
from utils.validators import (
    OrderIdValidator, QuantityValidator, AmountValidator,
    PointsValidator, PhoneValidator
)

logger = logging.getLogger(__name__)


class PriceService:
    @staticmethod
    def calculate_subtotal(unit_price: Decimal, quantity: int) -> Decimal:
        result = unit_price * quantity
        return result.quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
    
    @staticmethod
    def apply_discount(total_amount: Decimal, discount_type: str, 
                       discount_value: Decimal, max_discount: Optional[Decimal] = None,
                       min_order_amount: Optional[Decimal] = None) -> Tuple[Decimal, Decimal]:
        if min_order_amount and total_amount < min_order_amount:
            return Decimal('0'), total_amount
        
        if discount_type == 'percentage':
            discount_amount = total_amount * (1 - discount_value / 100)
            discount_amount = discount_amount.quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
            if max_discount and discount_amount > max_discount:
                discount_amount = max_discount
        else:
            discount_amount = discount_value
        
        if discount_amount > total_amount:
            discount_amount = total_amount
        
        final_amount = total_amount - discount_amount
        return discount_amount, final_amount
    
    @staticmethod
    def calculate_points_deduction(points: int, total_after_coupon: Decimal,
                                    min_points: Optional[int] = None) -> Tuple[int, Decimal]:
        points_rate = Decimal(str(getattr(settings, 'POINTS_EXCHANGE_RATE', '0.01')))
        min_usage = getattr(settings, 'MIN_POINTS_USAGE', 100)
        
        if min_points is not None:
            min_usage = min_points
        
        if points < min_usage:
            raise PointsException(f'积分不足，最低需要 {min_usage} 积分')
        
        max_points_value = total_after_coupon
        max_points_available = int(max_points_value / points_rate)
        
        points_to_use = min(points, max_points_available)
        
        if points_to_use < min_usage:
            return 0, Decimal('0')
        
        deduction = Decimal(points_to_use) * points_rate
        deduction = deduction.quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
        
        return points_to_use, deduction


class InventoryService:
    @staticmethod
    @transaction.atomic
    def reserve_stock(dish_id: int, quantity: int) -> Tuple[Dish, int]:
        try:
            dish = Dish.objects.select_for_update().get(id=dish_id)
        except Dish.DoesNotExist:
            raise ValidationException(f'菜品不存在: {dish_id}')
        
        if not dish.is_active:
            raise ValidationException(f'菜品已下架: {dish.name}')
        
        if dish.stock < quantity:
            raise InventoryException(
                f'菜品库存不足: {dish.name}，剩余 {dish.stock}',
                details={'dish_id': dish_id, 'available': dish.stock, 'requested': quantity}
            )
        
        original_stock = dish.stock
        dish.stock = F('stock') - quantity
        dish.save(update_fields=['stock'])
        
        dish.refresh_from_db()
        
        if dish.stock < 0:
            logger.error(f'Stock inconsistency detected for dish {dish_id}: {dish.stock}')
            raise InventoryException(f'菜品库存不足: {dish.name}')
        
        return dish, original_stock
    
    @staticmethod
    @transaction.atomic
    def release_stock(dish_id: int, quantity: int):
        try:
            dish = Dish.objects.select_for_update().get(id=dish_id)
            dish.stock = F('stock') + quantity
            dish.save(update_fields=['stock'])
            dish.refresh_from_db()
            return dish
        except Dish.DoesNotExist:
            logger.warning(f'Attempted to release stock for non-existent dish: {dish_id}')
            return None
    
    @staticmethod
    def batch_reserve(items: List[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
        reserved = {}
        
        for item in items:
            dish_id = item.get('dish_id') or (item.get('dish').id if item.get('dish') else None)
            quantity = item.get('quantity', 1)
            
            if not dish_id:
                raise ValidationException('缺少菜品ID')
            
            QuantityValidator.validate(quantity, 'quantity')
            
            dish, original_stock = InventoryService.reserve_stock(dish_id, quantity)
            reserved[dish_id] = {
                'dish': dish,
                'quantity': quantity,
                'original_stock': original_stock,
                'price': item.get('price') or dish.current_price
            }
        
        return reserved
    
    @staticmethod
    def batch_release(reserved: Dict[int, Dict[str, Any]]):
        for dish_id, info in reserved.items():
            InventoryService.release_stock(dish_id, info['quantity'])


class PointsService:
    @staticmethod
    @transaction.atomic
    def consume_points(user: User, points: int, order_no: str, 
                        reason: Optional[str] = None) -> int:
        PointsValidator.validate(points, 'points', allow_zero=False)
        
        try:
            member_profile = MemberProfile.objects.select_for_update().get(user=user)
        except MemberProfile.DoesNotExist:
            raise PointsException('用户没有会员资料')
        
        if member_profile.available_points < points:
            raise PointsException(
                f'积分不足: 可用 {member_profile.available_points}，需要 {points}',
                details={'available': member_profile.available_points, 'requested': points}
            )
        
        member_profile.available_points = F('available_points') - points
        member_profile.save(update_fields=['available_points'])
        
        member_profile.refresh_from_db()
        if member_profile.available_points < 0:
            logger.error(f'Points inconsistency for user {user.id}: {member_profile.available_points}')
            raise PointsException('积分不足')
        
        PointTransaction.objects.create(
            user=user,
            points=-points,
            type=PointTransaction.TransactionType.CONSUME,
            reason=reason or f'订单{order_no}积分抵扣',
            order_no=order_no
        )
        
        return points
    
    @staticmethod
    @transaction.atomic
    def add_points(user: User, points: int, order_no: Optional[str] = None,
                   reason: Optional[str] = None) -> int:
        PointsValidator.validate(points, 'points', allow_zero=False)
        
        try:
            member_profile = MemberProfile.objects.select_for_update().get(user=user)
        except MemberProfile.DoesNotExist:
            member_profile = MemberProfile.objects.create(
                user=user,
                level=MemberService.get_default_level()
            )
        
        member_profile.total_points = F('total_points') + points
        member_profile.available_points = F('available_points') + points
        member_profile.save(update_fields=['total_points', 'available_points'])
        
        PointTransaction.objects.create(
            user=user,
            points=points,
            type=PointTransaction.TransactionType.EARN,
            reason=reason or '获得积分',
            order_no=order_no
        )
        
        MemberService.check_level_upgrade(user)
        
        return points
    
    @staticmethod
    @transaction.atomic
    def refund_points(user: User, points: int, order_no: str):
        if points <= 0:
            return
        
        try:
            member_profile = MemberProfile.objects.select_for_update().get(user=user)
        except MemberProfile.DoesNotExist:
            logger.warning(f'Attempted to refund points for user without member profile: {user.id}')
            return
        
        member_profile.available_points = F('available_points') + points
        member_profile.save(update_fields=['available_points'])
        
        PointTransaction.objects.create(
            user=user,
            points=points,
            type=PointTransaction.TransactionType.ADJUST,
            reason=f'订单{order_no}取消，积分返还',
            order_no=order_no
        )
    
    @staticmethod
    def get_available_points(user: User) -> int:
        try:
            return MemberProfile.objects.get(user=user).available_points
        except MemberProfile.DoesNotExist:
            return 0


class MemberService:
    @staticmethod
    def get_default_level() -> MemberLevel:
        level = MemberLevel.objects.filter(is_active=True).order_by('level').first()
        if not level:
            level = MemberLevel.objects.create(
                name='普通会员',
                level=1,
                min_points=0,
                discount=Decimal('1.00'),
                description='基础会员等级'
            )
        return level
    
    @staticmethod
    @transaction.atomic
    def check_level_upgrade(user: User) -> Optional[MemberLevel]:
        try:
            member_profile = MemberProfile.objects.select_for_update().get(user=user)
        except MemberProfile.DoesNotExist:
            return None
        
        total_points = member_profile.total_points
        
        eligible_levels = MemberLevel.objects.filter(
            is_active=True,
            min_points__lte=total_points
        ).order_by('-level')
        
        if not eligible_levels:
            return None
        
        highest_level = eligible_levels.first()
        
        if highest_level.level > member_profile.level.level:
            old_level = member_profile.level
            member_profile.level = highest_level
            member_profile.save(update_fields=['level'])
            
            logger.info(
                f'User {user.id} upgraded from level {old_level.level} to {highest_level.level}'
            )
            
            return highest_level
        
        return None
    
    @staticmethod
    def get_member_discount(user: User) -> Decimal:
        try:
            member_profile = MemberProfile.objects.get(user=user)
            return member_profile.level.discount
        except (MemberProfile.DoesNotExist, AttributeError):
            return Decimal('1.00')
    
    @staticmethod
    def calculate_points_earned(order_amount: Decimal, user: User) -> int:
        base_points = int(order_amount)
        
        discount = MemberService.get_member_discount(user)
        if discount < Decimal('1.00'):
            bonus_multiplier = Decimal('1.00') + (Decimal('1.00') - discount)
            base_points = int(base_points * bonus_multiplier)
        
        return max(1, base_points)


class OrderCalculator:
    def __init__(self, user: User, restaurant, items: List[Dict], 
                 coupon_id: Optional[int] = None, use_points: bool = False):
        self.user = user
        self.restaurant = restaurant
        self.items = items
        self.coupon_id = coupon_id
        self.use_points = use_points
        self.errors: List[str] = []
    
    def calculate(self) -> Dict[str, Any]:
        items_total = Decimal('0')
        item_details = []
        
        for item in self.items:
            dish = item.get('dish')
            if not dish:
                raise ValidationException('缺少菜品信息')
            
            quantity = item.get('quantity', 1)
            QuantityValidator.validate(quantity, 'quantity')
            
            unit_price = dish.current_price
            
            selected_options = item.get('selected_options', [])
            for option in selected_options:
                price_adj = option.get('price_adjustment')
                if price_adj:
                    unit_price += Decimal(str(price_adj))
            
            subtotal = PriceService.calculate_subtotal(unit_price, quantity)
            items_total += subtotal
            
            item_details.append({
                'dish': dish,
                'dish_name': dish.name,
                'quantity': quantity,
                'unit_price': unit_price,
                'subtotal': subtotal,
                'selected_options': selected_options,
                'customer_remark': item.get('customer_remark', '')
            })
        
        member_discount = MemberService.get_member_discount(self.user)
        discount_amount = Decimal('0')
        used_coupon = None
        points_deduction = Decimal('0')
        points_used = 0
        
        if member_discount < Decimal('1.00'):
            discount_amount = items_total * (Decimal('1.00') - member_discount)
            discount_amount = discount_amount.quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
        
        if self.coupon_id:
            try:
                user_coupon = UserCoupon.objects.select_related('coupon').get(
                    id=self.coupon_id,
                    user=self.user,
                    status=UserCoupon.Status.UNUSED
                )
                coupon = user_coupon.coupon
                
                amount_for_coupon = items_total - discount_amount
                
                if amount_for_coupon >= coupon.min_order_amount:
                    coupon_discount, _ = PriceService.apply_discount(
                        amount_for_coupon,
                        coupon.discount_type,
                        coupon.discount_value,
                        coupon.max_discount
                    )
                    discount_amount += coupon_discount
                    used_coupon = user_coupon
                    
            except UserCoupon.DoesNotExist:
                pass
        
        delivery_fee = getattr(self.restaurant, 'delivery_fee', Decimal('0'))
        free_threshold = getattr(self.restaurant, 'free_delivery_threshold', Decimal('999999'))
        
        amount_after_discount = items_total - discount_amount
        
        if amount_after_discount >= free_threshold:
            delivery_fee = Decimal('0')
        
        packaging_fee = Decimal('2')
        
        if self.use_points:
            available_points = PointsService.get_available_points(self.user)
            if available_points > 0:
                try:
                    amount_for_points = amount_after_discount
                    points_used, points_deduction = PriceService.calculate_points_deduction(
                        available_points, amount_for_points
                    )
                except PointsException:
                    pass
        
        payable_amount = amount_after_discount - points_deduction + delivery_fee + packaging_fee
        if payable_amount < 0:
            payable_amount = Decimal('0')
        
        return {
            'items_total': items_total,
            'discount_amount': discount_amount,
            'delivery_fee': delivery_fee,
            'packaging_fee': packaging_fee,
            'points_used': points_used,
            'points_deduction': points_deduction,
            'payable_amount': payable_amount,
            'item_details': item_details,
            'used_coupon': used_coupon,
            'member_discount': member_discount,
        }


class OrderLockService:
    LOCK_KEY_PREFIX = 'order:lock:'
    LOCK_TIMEOUT = 30
    
    @staticmethod
    def get_dish_lock_key(dish_id: int) -> str:
        return f'{OrderLockService.LOCK_KEY_PREFIX}dish:{dish_id}'
    
    @staticmethod
    def get_user_lock_key(user_id: int) -> str:
        return f'{OrderLockService.LOCK_KEY_PREFIX}user:{user_id}'
    
    @staticmethod
    def get_order_lock_key(order_no: str) -> str:
        return f'{OrderLockService.LOCK_KEY_PREFIX}order:{order_no}'
