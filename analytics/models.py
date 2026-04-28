from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class DailySalesReport(models.Model):
    date = models.DateField('日期')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='daily_sales_reports', verbose_name='商家', blank=True, null=True)
    
    order_count = models.PositiveIntegerField('订单数量', default=0)
    valid_order_count = models.PositiveIntegerField('有效订单数量', default=0)
    cancelled_order_count = models.PositiveIntegerField('取消订单数量', default=0)
    
    total_revenue = models.DecimalField('总营收', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    net_revenue = models.DecimalField('净营收', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    avg_order_amount = models.DecimalField('平均客单价', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    new_user_count = models.PositiveIntegerField('新增用户数', default=0)
    active_user_count = models.PositiveIntegerField('活跃用户数', default=0)
    
    discount_amount = models.DecimalField('优惠总额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    refund_amount = models.DecimalField('退款总额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    completion_rate = models.DecimalField('订单完成率', max_digits=5, decimal_places=2, default=100.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    avg_delivery_time = models.PositiveIntegerField('平均配送时间(分钟)', default=30)
    on_time_rate = models.DecimalField('准时率', max_digits=5, decimal_places=2, default=95.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '日销售报表'
        verbose_name_plural = '日销售报表'
        unique_together = ['date', 'restaurant']
        ordering = ['-date']
        indexes = [
            models.Index(fields=['date']),
            models.Index(fields=['restaurant', 'date']),
        ]

    def __str__(self):
        if self.restaurant:
            return f'{self.restaurant.name} - {self.date}'
        return f'平台 - {self.date}'


class DishSalesReport(models.Model):
    date = models.DateField('日期')
    dish = models.ForeignKey('menu.Dish', on_delete=models.CASCADE, related_name='sales_reports', verbose_name='菜品')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='dish_sales_reports', verbose_name='商家')
    category = models.ForeignKey('menu.MenuCategory', on_delete=models.SET_NULL, related_name='sales_reports', verbose_name='分类', blank=True, null=True)
    
    sales_quantity = models.PositiveIntegerField('销售数量', default=0)
    sales_amount = models.DecimalField('销售金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    avg_rating = models.DecimalField('平均评分', max_digits=3, decimal_places=1, default=5.0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    review_count = models.PositiveIntegerField('评价数量', default=0)
    
    refund_quantity = models.PositiveIntegerField('退单数量', default=0)
    refund_amount = models.DecimalField('退单金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '菜品销售报表'
        verbose_name_plural = '菜品销售报表'
        unique_together = ['date', 'dish']
        ordering = ['-date', '-sales_quantity']
        indexes = [
            models.Index(fields=['date']),
            models.Index(fields=['dish', 'date']),
            models.Index(fields=['restaurant', 'date']),
        ]

    def __str__(self):
        return f'{self.dish.name} - {self.date}'


class UserBehaviorLog(models.Model):
    class BehaviorType(models.TextChoices):
        VIEW_RESTAURANT = 'view_restaurant', '浏览商家'
        VIEW_DISH = 'view_dish', '浏览菜品'
        ADD_CART = 'add_cart', '加入购物车'
        REMOVE_CART = 'remove_cart', '移除购物车'
        PLACE_ORDER = 'place_order', '下单'
        CANCEL_ORDER = 'cancel_order', '取消订单'
        PAY_SUCCESS = 'pay_success', '支付成功'
        RATE = 'rate', '评价'
        SHARE = 'share', '分享'
        COLLECT = 'collect', '收藏'
        SEARCH = 'search', '搜索'
        LOGIN = 'login', '登录'
        LOGOUT = 'logout', '登出'

    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='behavior_logs', verbose_name='用户', blank=True, null=True)
    session_id = models.CharField('会话ID', max_length=100, blank=True, null=True)
    
    behavior_type = models.CharField('行为类型', max_length=30, choices=BehaviorType.choices)
    
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.SET_NULL, related_name='behavior_logs', verbose_name='商家', blank=True, null=True)
    dish = models.ForeignKey('menu.Dish', on_delete=models.SET_NULL, related_name='behavior_logs', verbose_name='菜品', blank=True, null=True)
    order = models.ForeignKey('order.Order', on_delete=models.SET_NULL, related_name='behavior_logs', verbose_name='订单', blank=True, null=True)
    
    search_keyword = models.CharField('搜索关键词', max_length=200, blank=True, null=True)
    
    extra_data = models.JSONField('额外数据', default=dict, blank=True)
    
    ip_address = models.GenericIPAddressField('IP地址', blank=True, null=True)
    user_agent = models.CharField('用户代理', max_length=500, blank=True, null=True)
    device_type = models.CharField('设备类型', max_length=20, blank=True, null=True, choices=[('mobile', '移动端'), ('web', '网页端'), ('mini', '小程序')])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now, db_index=True)

    class Meta:
        verbose_name = '用户行为日志'
        verbose_name_plural = '用户行为日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['behavior_type', '-created_at']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f'{self.user.phone if self.user else "匿名"} - {self.get_behavior_type_display()}'


class PlatformOverview(models.Model):
    date = models.DateField('日期', unique=True)
    
    total_users = models.PositiveIntegerField('总用户数', default=0)
    active_users = models.PositiveIntegerField('活跃用户数', default=0)
    new_users = models.PositiveIntegerField('新增用户数', default=0)
    
    total_orders = models.PositiveIntegerField('总订单数', default=0)
    valid_orders = models.PositiveIntegerField('有效订单数', default=0)
    cancelled_orders = models.PositiveIntegerField('取消订单数', default=0)
    
    total_revenue = models.DecimalField('总营收', max_digits=14, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    net_revenue = models.DecimalField('净营收', max_digits=14, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    avg_order_amount = models.DecimalField('平均客单价', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    completion_rate = models.DecimalField('订单完成率', max_digits=5, decimal_places=2, default=100.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    total_restaurants = models.PositiveIntegerField('总商家数', default=0)
    active_restaurants = models.PositiveIntegerField('活跃商家数', default=0)
    new_restaurants = models.PositiveIntegerField('新增商家数', default=0)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '平台概览'
        verbose_name_plural = '平台概览'
        ordering = ['-date']

    def __str__(self):
        return f'平台概览 - {self.date}'


class UserRetention(models.Model):
    class RetentionType(models.TextChoices):
        DAY_1 = 'day_1', '次日留存'
        DAY_3 = 'day_3', '3日留存'
        DAY_7 = 'day_7', '7日留存'
        DAY_14 = 'day_14', '14日留存'
        DAY_30 = 'day_30', '30日留存'

    date = models.DateField('统计日期')
    retention_type = models.CharField('留存类型', max_length=20, choices=RetentionType.choices)
    
    new_users = models.PositiveIntegerField('新增用户数', default=0)
    retained_users = models.PositiveIntegerField('留存用户数', default=0)
    retention_rate = models.DecimalField('留存率', max_digits=5, decimal_places=2, default=0.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '用户留存'
        verbose_name_plural = '用户留存'
        unique_together = ['date', 'retention_type']
        ordering = ['-date', 'retention_type']

    def __str__(self):
        return f'{self.date} - {self.get_retention_type_display()}'
