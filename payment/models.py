from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
import uuid


class Payment(models.Model):
    class PaymentMethod(models.TextChoices):
        WECHAT = 'wechat', '微信支付'
        ALIPAY = 'alipay', '支付宝'
        BALANCE = 'balance', '余额支付'
        POINTS = 'points', '积分支付'
        CASH = 'cash', '现金支付'
        CARD = 'card', '银行卡'

    class PaymentStatus(models.TextChoices):
        PENDING = 'pending', '待支付'
        PROCESSING = 'processing', '处理中'
        SUCCESS = 'success', '支付成功'
        FAILED = 'failed', '支付失败'
        CANCELLED = 'cancelled', '已取消'
        REFUNDED = 'refunded', '已退款'
        PARTIAL_REFUND = 'partial_refund', '部分退款'

    payment_no = models.CharField('支付单号', max_length=50, unique=True, default=lambda: f'PAY{timezone.now().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:8].upper()}')
    order = models.ForeignKey('order.Order', on_delete=models.PROTECT, related_name='payments', verbose_name='订单')
    user = models.ForeignKey('user.User', on_delete=models.PROTECT, related_name='payments', verbose_name='用户')
    
    method = models.CharField('支付方式', max_length=20, choices=PaymentMethod.choices)
    status = models.CharField('支付状态', max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    
    amount = models.DecimalField('支付金额', max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    fee = models.DecimalField('手续费', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    third_party_trade_no = models.CharField('第三方交易号', max_length=100, blank=True, null=True)
    third_party_data = models.JSONField('第三方返回数据', default=dict, blank=True)
    
    paid_at = models.DateTimeField('支付时间', blank=True, null=True)
    expired_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    fail_reason = models.CharField('失败原因', max_length=200, blank=True, null=True)
    
    refunded_amount = models.DecimalField('已退款金额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '支付记录'
        verbose_name_plural = '支付记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment_no']),
            models.Index(fields=['order']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return self.payment_no


class Refund(models.Model):
    class RefundStatus(models.TextChoices):
        PENDING = 'pending', '待处理'
        PROCESSING = 'processing', '处理中'
        SUCCESS = 'success', '退款成功'
        FAILED = 'failed', '退款失败'
        REJECTED = 'rejected', '已拒绝'

    refund_no = models.CharField('退款单号', max_length=50, unique=True, default=lambda: f'RF{timezone.now().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:6].upper()}')
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='refunds', verbose_name='支付记录')
    order = models.ForeignKey('order.Order', on_delete=models.PROTECT, related_name='refunds', verbose_name='订单')
    user = models.ForeignKey('user.User', on_delete=models.PROTECT, related_name='refunds', verbose_name='用户')
    
    amount = models.DecimalField('退款金额', max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    
    reason = models.CharField('退款原因', max_length=200)
    description = models.TextField('退款说明', blank=True, null=True)
    
    status = models.CharField('退款状态', max_length=20, choices=RefundStatus.choices, default=RefundStatus.PENDING)
    
    third_party_refund_no = models.CharField('第三方退款号', max_length=100, blank=True, null=True)
    third_party_data = models.JSONField('第三方返回数据', default=dict, blank=True)
    
    processed_by = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='processed_refunds', verbose_name='处理人', blank=True, null=True)
    processed_at = models.DateTimeField('处理时间', blank=True, null=True)
    
    reject_reason = models.CharField('拒绝原因', max_length=200, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '退款记录'
        verbose_name_plural = '退款记录'
        ordering = ['-created_at']

    def __str__(self):
        return self.refund_no


class UserBalance(models.Model):
    user = models.OneToOneField('user.User', on_delete=models.CASCADE, related_name='balance', verbose_name='用户')
    balance = models.DecimalField('余额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    frozen_balance = models.DecimalField('冻结余额', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    total_recharge = models.DecimalField('累计充值', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    total_withdraw = models.DecimalField('累计提现', max_digits=12, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户余额'
        verbose_name_plural = '用户余额'

    def __str__(self):
        return f'{self.user.phone} - 余额: {self.balance}'


class BalanceTransaction(models.Model):
    class TransactionType(models.TextChoices):
        RECHARGE = 'recharge', '充值'
        PAYMENT = 'payment', '支付'
        REFUND = 'refund', '退款'
        WITHDRAW = 'withdraw', '提现'
        ADJUST = 'adjust', '调整'
        REWARD = 'reward', '奖励'

    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='balance_transactions', verbose_name='用户')
    transaction_type = models.CharField('交易类型', max_length=20, choices=TransactionType.choices)
    amount = models.DecimalField('金额', max_digits=12, decimal_places=2)
    
    before_balance = models.DecimalField('变更前余额', max_digits=12, decimal_places=2)
    after_balance = models.DecimalField('变更后余额', max_digits=12, decimal_places=2)
    
    description = models.CharField('描述', max_length=200, blank=True)
    related_order = models.ForeignKey('order.Order', on_delete=models.SET_NULL, related_name='balance_transactions', verbose_name='关联订单', blank=True, null=True)
    related_payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, related_name='balance_transactions', verbose_name='关联支付', blank=True, null=True)
    
    third_party_trade_no = models.CharField('第三方交易号', max_length=100, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '余额交易记录'
        verbose_name_plural = '余额交易记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f'{self.user.phone} - {self.get_transaction_type_display()} - {self.amount}'


class RechargeOrder(models.Model):
    class RechargeStatus(models.TextChoices):
        PENDING = 'pending', '待支付'
        SUCCESS = 'success', '充值成功'
        FAILED = 'failed', '充值失败'
        CANCELLED = 'cancelled', '已取消'

    recharge_no = models.CharField('充值单号', max_length=50, unique=True, default=lambda: f'RC{timezone.now().strftime("%Y%m%d%H%M%S")}{uuid.uuid4().hex[:6].upper()}')
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='recharge_orders', verbose_name='用户')
    
    amount = models.DecimalField('充值金额', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    bonus_amount = models.DecimalField('赠送金额', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    
    payment_method = models.CharField('支付方式', max_length=20, choices=Payment.PaymentMethod.choices)
    status = models.CharField('状态', max_length=20, choices=RechargeStatus.choices, default=RechargeStatus.PENDING)
    
    third_party_trade_no = models.CharField('第三方交易号', max_length=100, blank=True, null=True)
    
    paid_at = models.DateTimeField('支付时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '充值订单'
        verbose_name_plural = '充值订单'
        ordering = ['-created_at']

    def __str__(self):
        return self.recharge_no


class RechargePackage(models.Model):
    name = models.CharField('套餐名称', max_length=100)
    amount = models.DecimalField('充值金额', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    bonus_amount = models.DecimalField('赠送金额', max_digits=10, decimal_places=2, default=0.00, validators=[MinValueValidator(0)])
    bonus_points = models.PositiveIntegerField('赠送积分', default=0)
    
    description = models.CharField('描述', max_length=200, blank=True)
    is_featured = models.BooleanField('是否推荐', default=False)
    is_active = models.BooleanField('是否启用', default=True)
    
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    valid_from = models.DateTimeField('有效开始时间', blank=True, null=True)
    valid_to = models.DateTimeField('有效结束时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '充值套餐'
        verbose_name_plural = '充值套餐'
        ordering = ['sort_order', 'amount']

    def __str__(self):
        return f'{self.name} - 充{self.amount}送{self.bonus_amount}'
