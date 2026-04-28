from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid


class Coupon(models.Model):
    class CouponType(models.TextChoices):
        DISCOUNT = 'discount', '折扣券'
        CASH = 'cash', '现金券'
        FREE_SHIPPING = 'free_shipping', '免邮券'
        GIFT = 'gift', '赠品券'

    class DiscountType(models.TextChoices):
        PERCENTAGE = 'percentage', '百分比折扣'
        FIXED = 'fixed', '固定金额减免'

    class ScopeType(models.TextChoices):
        GLOBAL = 'global', '全场通用'
        RESTAURANT = 'restaurant', '指定商家'
        CATEGORY = 'category', '指定分类'
        DISH = 'dish', '指定菜品'

    coupon_no = models.CharField('优惠券编号', max_length=50, unique=True, default=lambda: f'CP{uuid.uuid4().hex[:10].upper()}')
    name = models.CharField('优惠券名称', max_length=100)
    description = models.TextField('优惠券描述', max_length=500, blank=True)
    
    type = models.CharField('优惠券类型', max_length=20, choices=CouponType.choices, default=CouponType.CASH)
    discount_type = models.CharField('折扣类型', max_length=20, choices=DiscountType.choices, default=DiscountType.FIXED)
    
    discount_value = models.DecimalField('折扣值', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    max_discount = models.DecimalField('最大折扣金额', max_digits=10, decimal_places=2, blank=True, null=True, help_text='百分比折扣时的最大减免金额')
    
    min_order_amount = models.DecimalField('最低消费金额', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    scope_type = models.CharField('适用范围', max_length=20, choices=ScopeType.choices, default=ScopeType.GLOBAL)
    scope_restaurants = models.ManyToManyField('restaurant.Restaurant', related_name='coupons', verbose_name='适用商家', blank=True)
    scope_categories = models.ManyToManyField('menu.MenuCategory', related_name='coupons', verbose_name='适用分类', blank=True)
    scope_dishes = models.ManyToManyField('menu.Dish', related_name='coupons', verbose_name='适用菜品', blank=True)
    
    total_quantity = models.PositiveIntegerField('发放总量', default=1000)
    collected_quantity = models.PositiveIntegerField('已领取数量', default=0)
    used_quantity = models.PositiveIntegerField('已使用数量', default=0)
    
    limit_per_user = models.PositiveIntegerField('每人限领数量', default=1)
    
    is_new_user_only = models.BooleanField('仅限新用户', default=False)
    is_member_only = models.BooleanField('仅限会员', default=False)
    member_levels = models.ManyToManyField('user.MemberLevel', related_name='coupons', verbose_name='适用会员等级', blank=True)
    
    valid_from = models.DateTimeField('有效期开始时间')
    valid_to = models.DateTimeField('有效期结束时间')
    
    is_active = models.BooleanField('是否启用', default=True)
    is_featured = models.BooleanField('是否推荐', default=False)
    
    image = models.ImageField('优惠券图片', upload_to='coupons/', blank=True, null=True)
    
    created_by = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='created_coupons', verbose_name='创建人', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '优惠券'
        verbose_name_plural = '优惠券'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['coupon_no']),
            models.Index(fields=['type', 'is_active']),
        ]

    def __str__(self):
        return f'{self.name} - {self.coupon_no}'

    @property
    def is_expired(self):
        return timezone.now() > self.valid_to

    @property
    def is_available(self):
        return (
            self.is_active and
            not self.is_expired and
            self.collected_quantity < self.total_quantity
        )


class UserCoupon(models.Model):
    class Status(models.TextChoices):
        UNUSED = 'unused', '未使用'
        USED = 'used', '已使用'
        EXPIRED = 'expired', '已过期'
        LOCKED = 'locked', '已锁定'

    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='coupons', verbose_name='用户')
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='user_coupons', verbose_name='优惠券')
    
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.UNUSED)
    
    collected_at = models.DateTimeField('领取时间', default=timezone.now)
    used_at = models.DateTimeField('使用时间', blank=True, null=True)
    locked_at = models.DateTimeField('锁定时间', blank=True, null=True)
    
    used_order = models.ForeignKey('order.Order', on_delete=models.SET_NULL, related_name='used_coupons', verbose_name='使用订单', blank=True, null=True)
    locked_order = models.ForeignKey('order.Order', on_delete=models.SET_NULL, related_name='locked_coupons', verbose_name='锁定订单', blank=True, null=True)
    
    valid_from = models.DateTimeField('有效期开始时间')
    valid_to = models.DateTimeField('有效期结束时间')
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户优惠券'
        verbose_name_plural = '用户优惠券'
        unique_together = ['user', 'coupon', 'collected_at']
        ordering = ['-collected_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['valid_to']),
        ]

    def __str__(self):
        return f'{self.user.phone} - {self.coupon.name}'

    @property
    def is_expired(self):
        return timezone.now() > self.valid_to


class Promotion(models.Model):
    class PromotionType(models.TextChoices):
        FULL_REDUCTION = 'full_reduction', '满减活动'
        FULL_DISCOUNT = 'full_discount', '满折活动'
        BUY_GIFT = 'buy_gift', '买赠活动'
        SPECIAL_PRICE = 'special_price', '特价活动'
        NEW_USER = 'new_user', '新用户活动'
        MEMBER = 'member', '会员专享'

    class ScopeType(models.TextChoices):
        GLOBAL = 'global', '平台活动'
        RESTAURANT = 'restaurant', '商家活动'

    name = models.CharField('活动名称', max_length=100)
    description = models.TextField('活动描述', max_length=1000, blank=True)
    
    type = models.CharField('活动类型', max_length=30, choices=PromotionType.choices)
    scope_type = models.CharField('活动范围', max_length=20, choices=ScopeType.choices, default=ScopeType.GLOBAL)
    
    rules = models.JSONField('活动规则', default=dict, help_text='存储活动的详细规则配置')
    
    valid_from = models.DateTimeField('活动开始时间')
    valid_to = models.DateTimeField('活动结束时间')
    
    is_active = models.BooleanField('是否启用', default=True)
    is_featured = models.BooleanField('是否推荐', default=False)
    
    image = models.ImageField('活动图片', upload_to='promotions/', blank=True, null=True)
    banner_image = models.ImageField('活动banner', upload_to='promotion_banners/', blank=True, null=True)
    
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    created_by = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='created_promotions', verbose_name='创建人', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '营销活动'
        verbose_name_plural = '营销活动'
        ordering = ['-sort_order', '-created_at']

    def __str__(self):
        return self.name

    @property
    def is_active_now(self):
        now = timezone.now()
        return self.is_active and self.valid_from <= now <= self.valid_to


class PromotionRestaurant(models.Model):
    promotion = models.ForeignKey(Promotion, on_delete=models.CASCADE, related_name='restaurants', verbose_name='活动')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='promotions', verbose_name='商家')
    
    is_excluded = models.BooleanField('是否排除', default=False, help_text='如果是平台活动，可以排除某些商家')
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '活动商家关联'
        verbose_name_plural = '活动商家关联'
        unique_together = ['promotion', 'restaurant']

    def __str__(self):
        return f'{self.promotion.name} - {self.restaurant.name}'


class PromotionDish(models.Model):
    promotion = models.ForeignKey(Promotion, on_delete=models.CASCADE, related_name='dishes', verbose_name='活动')
    dish = models.ForeignKey('menu.Dish', on_delete=models.CASCADE, related_name='promotions', verbose_name='菜品')
    
    special_price = models.DecimalField('活动价格', max_digits=10, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '活动菜品关联'
        verbose_name_plural = '活动菜品关联'
        unique_together = ['promotion', 'dish']

    def __str__(self):
        return f'{self.promotion.name} - {self.dish.name}'


class FlashSale(models.Model):
    name = models.CharField('秒杀活动名称', max_length=100)
    description = models.TextField('活动描述', blank=True)
    
    dish = models.ForeignKey('menu.Dish', on_delete=models.CASCADE, related_name='flash_sales', verbose_name='秒杀菜品')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='flash_sales', verbose_name='商家')
    
    original_price = models.DecimalField('原价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    flash_price = models.DecimalField('秒杀价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    total_quantity = models.PositiveIntegerField('总数量')
    sold_quantity = models.PositiveIntegerField('已售数量', default=0)
    limit_per_user = models.PositiveIntegerField('每人限购数量', default=1)
    
    start_time = models.DateTimeField('开始时间')
    end_time = models.DateTimeField('结束时间')
    
    is_active = models.BooleanField('是否启用', default=True)
    
    image = models.ImageField('秒杀图片', upload_to='flash_sales/', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '秒杀活动'
        verbose_name_plural = '秒杀活动'
        ordering = ['-start_time']

    def __str__(self):
        return self.name

    @property
    def is_ongoing(self):
        now = timezone.now()
        return self.is_active and self.start_time <= now <= self.end_time

    @property
    def remaining_quantity(self):
        return self.total_quantity - self.sold_quantity


class FlashSaleOrder(models.Model):
    flash_sale = models.ForeignKey(FlashSale, on_delete=models.CASCADE, related_name='orders', verbose_name='秒杀活动')
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='flash_sale_orders', verbose_name='用户')
    order = models.OneToOneField('order.Order', on_delete=models.SET_NULL, related_name='flash_sale_order', verbose_name='订单', blank=True, null=True)
    
    quantity = models.PositiveIntegerField('购买数量', default=1)
    price = models.DecimalField('购买价格', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '秒杀订单'
        verbose_name_plural = '秒杀订单'
        unique_together = ['flash_sale', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.flash_sale.name} - {self.user.phone}'
