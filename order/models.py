from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid


class Order(models.Model):
    class OrderType(models.TextChoices):
        DINE_IN = 'dine_in', '堂食'
        TAKEAWAY = 'takeaway', '自提'
        DELIVERY = 'delivery', '外卖配送'

    class OrderStatus(models.TextChoices):
        PENDING = 'pending', '待支付'
        PAID = 'paid', '已支付'
        CONFIRMED = 'confirmed', '商家已确认'
        PREPARING = 'preparing', '制作中'
        READY = 'ready', '待配送/待取餐'
        DELIVERING = 'delivering', '配送中'
        COMPLETED = 'completed', '已完成'
        CANCELLED = 'cancelled', '已取消'
        REFUNDED = 'refunded', '已退款'

    class OrderSource(models.TextChoices):
        WECHAT_MINI = 'wechat_mini', '微信小程序'
        WECHAT_OFFICIAL = 'wechat_official', '微信公众号'
        APP = 'app', 'APP'
        WEB = 'web', '网页'

    order_no = models.CharField('订单号', max_length=50, unique=True, default=lambda: f'ORD{timezone.now().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:6].upper()}')
    user = models.ForeignKey('user.User', on_delete=models.PROTECT, related_name='orders', verbose_name='用户')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.PROTECT, related_name='orders', verbose_name='商家')
    
    order_type = models.CharField('订单类型', max_length=20, choices=OrderType.choices, default=OrderType.DELIVERY)
    status = models.CharField('订单状态', max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    source = models.CharField('订单来源', max_length=30, choices=OrderSource.choices, default=OrderSource.WECHAT_MINI)
    
    is_reservation = models.BooleanField('是否预约单', default=False)
    reservation_time = models.DateTimeField('预约时间', blank=True, null=True)
    
    is_group_buy = models.BooleanField('是否拼单', default=False)
    group_buy_id = models.CharField('拼单ID', max_length=50, blank=True, null=True)
    
    address = models.ForeignKey('user.UserAddress', on_delete=models.SET_NULL, related_name='orders', verbose_name='收货地址', blank=True, null=True)
    address_detail = models.TextField('地址详情', blank=True, help_text='下单时的地址快照')
    
    contact_name = models.CharField('联系人', max_length=50, blank=True)
    contact_phone = models.CharField('联系电话', max_length=11, blank=True)
    
    table_no = models.CharField('桌号', max_length=20, blank=True, null=True, help_text='堂食专用')
    
    total_amount = models.DecimalField('商品总价', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    discount_amount = models.DecimalField('优惠金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    delivery_fee = models.DecimalField('配送费', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    packaging_fee = models.DecimalField('打包费', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    payable_amount = models.DecimalField('应付金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    paid_amount = models.DecimalField('实付金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    coupon = models.ForeignKey('marketing.Coupon', on_delete=models.SET_NULL, related_name='orders', verbose_name='使用的优惠券', blank=True, null=True)
    points_used = models.PositiveIntegerField('使用积分', default=0)
    points_deduction = models.DecimalField('积分抵扣金额', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    customer_remark = models.TextField('用户备注', max_length=200, blank=True)
    merchant_remark = models.TextField('商家备注', max_length=200, blank=True)
    
    is_rated = models.BooleanField('是否已评价', default=False)
    
    estimated_delivery_time = models.PositiveIntegerField('预计配送时间(分钟)', default=30)
    actual_delivery_time = models.PositiveIntegerField('实际配送时间(分钟)', blank=True, null=True)
    
    paid_at = models.DateTimeField('支付时间', blank=True, null=True)
    confirmed_at = models.DateTimeField('商家确认时间', blank=True, null=True)
    preparing_at = models.DateTimeField('开始制作时间', blank=True, null=True)
    ready_at = models.DateTimeField('准备完成时间', blank=True, null=True)
    delivering_at = models.DateTimeField('开始配送时间', blank=True, null=True)
    completed_at = models.DateTimeField('完成时间', blank=True, null=True)
    cancelled_at = models.DateTimeField('取消时间', blank=True, null=True)
    
    cancel_reason = models.CharField('取消原因', max_length=200, blank=True)
    cancelled_by = models.CharField('取消方', max_length=20, blank=True, choices=[('user', '用户'), ('merchant', '商家'), ('system', '系统')])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '订单'
        verbose_name_plural = '订单'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order_no']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['restaurant', '-created_at']),
            models.Index(fields=['status', '-created_at']),
        ]

    def __str__(self):
        return self.order_no

    def calculate_total(self):
        items_total = sum(item.subtotal for item in self.items.all())
        self.total_amount = items_total
        self.payable_amount = self.total_amount - self.discount_amount + self.delivery_fee + self.packaging_fee
        return self.payable_amount


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items', verbose_name='订单')
    dish = models.ForeignKey('menu.Dish', on_delete=models.SET_NULL, related_name='order_items', verbose_name='菜品', blank=True, null=True)
    
    dish_name = models.CharField('菜品名称', max_length=100)
    dish_image = models.ImageField('菜品图片', upload_to='order_items/', blank=True, null=True)
    dish_image_url = models.URLField('菜品图片URL', blank=True, null=True)
    
    quantity = models.PositiveIntegerField('数量', default=1, validators=[MinValueValidator(1)])
    unit_price = models.DecimalField('单价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    subtotal = models.DecimalField('小计', max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    
    selected_options = models.JSONField('已选选项', default=list, blank=True, help_text='存储用户选择的菜品选项')
    
    customer_remark = models.CharField('备注', max_length=100, blank=True)
    
    is_cooked = models.BooleanField('是否已制作', default=False)
    cooked_at = models.DateTimeField('制作完成时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '订单明细'
        verbose_name_plural = '订单明细'
        ordering = ['id']

    def __str__(self):
        return f'{self.order.order_no} - {self.dish_name} x{self.quantity}'


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history', verbose_name='订单')
    status = models.CharField('状态', max_length=20, choices=Order.OrderStatus.choices)
    operator = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='order_status_changes', verbose_name='操作人', blank=True, null=True)
    operator_type = models.CharField('操作人类型', max_length=20, blank=True, choices=[('user', '用户'), ('merchant', '商家'), ('delivery', '配送员'), ('system', '系统')])
    remark = models.CharField('备注', max_length=200, blank=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '订单状态历史'
        verbose_name_plural = '订单状态历史'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.order_no} - {self.get_status_display()}'


class DeliveryTracking(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='delivery_tracking', verbose_name='订单')
    delivery_person = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='deliveries', verbose_name='配送员', blank=True, null=True)
    
    current_latitude = models.DecimalField('当前纬度', max_digits=10, decimal_places=7, blank=True, null=True)
    current_longitude = models.DecimalField('当前经度', max_digits=10, decimal_places=7, blank=True, null=True)
    
    estimated_arrival_time = models.DateTimeField('预计到达时间', blank=True, null=True)
    distance_remaining = models.DecimalField('剩余距离(km)', max_digits=5, decimal_places=2, blank=True, null=True)
    
    pickup_at = models.DateTimeField('取餐时间', blank=True, null=True)
    delivered_at = models.DateTimeField('送达时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '配送追踪'
        verbose_name_plural = '配送追踪'

    def __str__(self):
        return f'{self.order.order_no} - 配送追踪'


class DeliveryLocationHistory(models.Model):
    tracking = models.ForeignKey(DeliveryTracking, on_delete=models.CASCADE, related_name='location_history', verbose_name='配送追踪')
    latitude = models.DecimalField('纬度', max_digits=10, decimal_places=7)
    longitude = models.DecimalField('经度', max_digits=10, decimal_places=7)
    created_at = models.DateTimeField('记录时间', default=timezone.now)

    class Meta:
        verbose_name = '配送位置历史'
        verbose_name_plural = '配送位置历史'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.tracking.order.order_no} - {self.created_at}'


class GroupBuy(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', '拼单中'
        COMPLETED = 'completed', '拼单成功'
        FAILED = 'failed', '拼单失败'
        CANCELLED = 'cancelled', '已取消'

    group_no = models.CharField('拼单号', max_length=50, unique=True, default=lambda: f'GB{timezone.now().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:6].upper()}')
    initiator = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='initiated_group_buys', verbose_name='发起人')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='group_buys', verbose_name='商家')
    
    min_people = models.PositiveIntegerField('最少人数', default=2)
    max_people = models.PositiveIntegerField('最多人数', default=10)
    current_people = models.PositiveIntegerField('当前人数', default=1)
    
    discount_rule = models.JSONField('优惠规则', default=dict, blank=True, help_text='如：{"2人": "9折", "3人": "85折"}')
    
    expire_at = models.DateTimeField('过期时间')
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.PENDING)
    
    share_url = models.URLField('分享链接', blank=True, null=True)
    share_qr_code = models.ImageField('分享二维码', upload_to='group_buy_qrcodes/', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '拼单'
        verbose_name_plural = '拼单'
        ordering = ['-created_at']

    def __str__(self):
        return self.group_no


class GroupBuyParticipant(models.Model):
    group_buy = models.ForeignKey(GroupBuy, on_delete=models.CASCADE, related_name='participants', verbose_name='拼单')
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='group_buys', verbose_name='参与者')
    order = models.OneToOneField(Order, on_delete=models.SET_NULL, related_name='group_buy_participant', verbose_name='订单', blank=True, null=True)
    
    is_initiator = models.BooleanField('是否发起人', default=False)
    joined_at = models.DateTimeField('加入时间', default=timezone.now)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '拼单参与者'
        verbose_name_plural = '拼单参与者'
        unique_together = ['group_buy', 'user']
        ordering = ['joined_at']

    def __str__(self):
        return f'{self.group_buy.group_no} - {self.user.phone}'


class OfflineOrder(models.Model):
    class SyncStatus(models.TextChoices):
        PENDING = 'pending', '待同步'
        SYNCING = 'syncing', '同步中'
        SUCCESS = 'success', '同步成功'
        FAILED = 'failed', '同步失败'

    offline_id = models.CharField('离线订单ID', max_length=50, unique=True)
    user = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='offline_orders', verbose_name='用户', blank=True, null=True)
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.SET_NULL, related_name='offline_orders', verbose_name='商家', blank=True, null=True)
    
    order_data = models.JSONField('订单数据')
    
    sync_status = models.CharField('同步状态', max_length=20, choices=SyncStatus.choices, default=SyncStatus.PENDING)
    sync_attempts = models.PositiveIntegerField('同步尝试次数', default=0)
    last_sync_error = models.TextField('最后同步错误', blank=True, null=True)
    
    synced_order = models.OneToOneField(Order, on_delete=models.SET_NULL, related_name='offline_order', verbose_name='同步后的订单', blank=True, null=True)
    synced_at = models.DateTimeField('同步时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '离线订单'
        verbose_name_plural = '离线订单'
        ordering = ['-created_at']

    def __str__(self):
        return self.offline_id
