from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class Restaurant(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        PENDING = 'pending', '待审核'
        APPROVED = 'approved', '已通过'
        REJECTED = 'rejected', '已拒绝'
        SUSPENDED = 'suspended', '已暂停'

    class BusinessType(models.TextChoices):
        CHINESE = 'chinese', '中餐'
        WESTERN = 'western', '西餐'
        JAPANESE = 'japanese', '日料'
        KOREAN = 'korean', '韩餐'
        FAST_FOOD = 'fast_food', '快餐'
        DESSERT = 'dessert', '甜品'
        DRINK = 'drink', '饮品'
        OTHER = 'other', '其他'

    name = models.CharField('商家名称', max_length=100)
    logo = models.ImageField('商家Logo', upload_to='restaurant_logos/', blank=True, null=True)
    description = models.TextField('商家描述', max_length=1000, blank=True)
    
    owner = models.OneToOneField('user.User', on_delete=models.PROTECT, related_name='owned_restaurant', verbose_name='商家负责人')
    manager_phone = models.CharField('店长电话', max_length=11, blank=True)
    
    province = models.CharField('省份', max_length=50)
    city = models.CharField('城市', max_length=50)
    district = models.CharField('区/县', max_length=50)
    address = models.CharField('详细地址', max_length=200)
    latitude = models.DecimalField('纬度', max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField('经度', max_digits=10, decimal_places=7, blank=True, null=True)
    
    business_type = models.CharField('经营类型', max_length=20, choices=BusinessType.choices, default=BusinessType.CHINESE)
    
    business_license = models.ImageField('营业执照', upload_to='restaurant_licenses/', blank=True, null=True)
    food_license = models.ImageField('食品经营许可证', upload_to='restaurant_licenses/', blank=True, null=True)
    
    opening_time = models.TimeField('开门时间', default=timezone.now().time)
    closing_time = models.TimeField('关门时间', default=timezone.now().time)
    is_24_hours = models.BooleanField('是否24小时营业', default=False)
    
    min_order_amount = models.DecimalField('最低起送价', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    delivery_fee = models.DecimalField('配送费', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    free_delivery_threshold = models.DecimalField('免配送费门槛', max_digits=10, decimal_places=2, default=99999.99, validators=[MinValueValidator(0)])
    
    delivery_radius = models.DecimalField('配送半径(km)', max_digits=5, decimal_places=2, default=5.00, validators=[MinValueValidator(0)])
    avg_delivery_time = models.PositiveIntegerField('平均配送时间(分钟)', default=30)
    
    rating = models.DecimalField('评分', max_digits=3, decimal_places=1, default=5.0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    order_count = models.PositiveIntegerField('订单数量', default=0)
    review_count = models.PositiveIntegerField('评价数量', default=0)
    
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.DRAFT)
    reject_reason = models.TextField('拒绝原因', blank=True, null=True)
    
    is_featured = models.BooleanField('是否推荐', default=False)
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    tags = models.JSONField('标签', default=list, blank=True, help_text='如：["新店开业", "满减活动"]')
    images = models.JSONField('商家图片', default=list, blank=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '商家'
        verbose_name_plural = '商家'
        ordering = ['-sort_order', '-rating', '-order_count']

    def __str__(self):
        return self.name

    @property
    def is_open(self):
        if self.is_24_hours:
            return True
        now = timezone.localtime().time()
        if self.opening_time <= self.closing_time:
            return self.opening_time <= now <= self.closing_time
        else:
            return now >= self.opening_time or now <= self.closing_time


class RestaurantStaff(models.Model):
    class Role(models.TextChoices):
        MANAGER = 'manager', '店长'
        CASHIER = 'cashier', '收银员'
        CHEF = 'chef', '厨师'
        WAITER = 'waiter', '服务员'
        DELIVERY = 'delivery', '配送员'

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='staffs', verbose_name='商家')
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='restaurant_staffs', verbose_name='用户')
    role = models.CharField('角色', max_length=20, choices=Role.choices, default=Role.WAITER)
    is_active = models.BooleanField('是否在职', default=True)
    joined_at = models.DateTimeField('入职时间', default=timezone.now)
    left_at = models.DateTimeField('离职时间', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '商家员工'
        verbose_name_plural = '商家员工'
        unique_together = ['restaurant', 'user']
        ordering = ['-is_active', 'role', 'joined_at']

    def __str__(self):
        return f'{self.restaurant.name} - {self.user.phone} - {self.get_role_display()}'


class BusinessHours(models.Model):
    class WeekDay(models.IntegerChoices):
        MONDAY = 1, '周一'
        TUESDAY = 2, '周二'
        WEDNESDAY = 3, '周三'
        THURSDAY = 4, '周四'
        FRIDAY = 5, '周五'
        SATURDAY = 6, '周六'
        SUNDAY = 7, '周日'

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='business_hours', verbose_name='商家')
    week_day = models.PositiveSmallIntegerField('星期', choices=WeekDay.choices)
    opening_time = models.TimeField('开门时间')
    closing_time = models.TimeField('关门时间')
    is_closed = models.BooleanField('是否休息', default=False)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '营业时间'
        verbose_name_plural = '营业时间'
        unique_together = ['restaurant', 'week_day']
        ordering = ['week_day']

    def __str__(self):
        return f'{self.restaurant.name} - {self.get_week_day_display()}'


class DeliveryZone(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='delivery_zones', verbose_name='商家')
    name = models.CharField('区域名称', max_length=50)
    
    min_order_amount = models.DecimalField('最低起送价', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    delivery_fee = models.DecimalField('配送费', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    free_delivery_threshold = models.DecimalField('免配送费门槛', max_digits=10, decimal_places=2, default=99999.99, validators=[MinValueValidator(0)])
    
    estimated_time = models.PositiveIntegerField('预计送达时间(分钟)', default=30)
    
    boundary = models.JSONField('区域边界', default=dict, blank=True, help_text='GeoJSON格式的多边形边界')
    is_active = models.BooleanField('是否启用', default=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '配送区域'
        verbose_name_plural = '配送区域'
        ordering = ['name']

    def __str__(self):
        return f'{self.restaurant.name} - {self.name}'


class RestaurantStatistics(models.Model):
    restaurant = models.OneToOneField(Restaurant, on_delete=models.CASCADE, related_name='statistics', verbose_name='商家')
    
    today_orders = models.PositiveIntegerField('今日订单数', default=0)
    today_revenue = models.DecimalField('今日营收', max_digits=12, decimal_places=2, default=0.00)
    
    week_orders = models.PositiveIntegerField('本周订单数', default=0)
    week_revenue = models.DecimalField('本周营收', max_digits=12, decimal_places=2, default=0.00)
    
    month_orders = models.PositiveIntegerField('本月订单数', default=0)
    month_revenue = models.DecimalField('本月营收', max_digits=12, decimal_places=2, default=0.00)
    
    total_orders = models.PositiveIntegerField('总订单数', default=0)
    total_revenue = models.DecimalField('总营收', max_digits=12, decimal_places=2, default=0.00)
    
    avg_order_amount = models.DecimalField('平均客单价', max_digits=10, decimal_places=2, default=0.00)
    completion_rate = models.DecimalField('完成率', max_digits=5, decimal_places=2, default=100.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    avg_delivery_time = models.PositiveIntegerField('平均配送时间(分钟)', default=30)
    on_time_rate = models.DecimalField('准时率', max_digits=5, decimal_places=2, default=95.00, validators=[MinValueValidator(0), MaxValueValidator(100)])
    
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '商家统计'
        verbose_name_plural = '商家统计'

    def __str__(self):
        return f'{self.restaurant.name} - 统计数据'
