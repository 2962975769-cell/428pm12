from django.db import models
from django.utils import timezone
import uuid


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        SYSTEM = 'system', '系统通知'
        ORDER = 'order', '订单通知'
        PAYMENT = 'payment', '支付通知'
        PROMOTION = 'promotion', '营销通知'
        REVIEW = 'review', '评价通知'
        COUPON = 'coupon', '优惠券通知'
        MEMBER = 'member', '会员通知'
        DELIVERY = 'delivery', '配送通知'

    class TargetType(models.TextChoices):
        ALL = 'all', '全部用户'
        USER = 'user', '指定用户'
        MERCHANT = 'merchant', '商家'
        ADMIN = 'admin', '管理员'
        MEMBER = 'member', '会员'

    title = models.CharField('通知标题', max_length=200)
    content = models.TextField('通知内容', max_length=1000, blank=True)
    
    type = models.CharField('通知类型', max_length=20, choices=NotificationType.choices, default=NotificationType.SYSTEM)
    target_type = models.CharField('目标类型', max_length=20, choices=TargetType.choices, default=TargetType.ALL)
    
    image = models.ImageField('通知图片', upload_to='notifications/', blank=True, null=True)
    jump_url = models.URLField('跳转链接', blank=True, null=True)
    jump_type = models.CharField('跳转类型', max_length=50, blank=True, help_text='如：order_detail, restaurant_detail')
    jump_params = models.JSONField('跳转参数', default=dict, blank=True)
    
    is_publish = models.BooleanField('是否已发布', default=False)
    publish_time = models.DateTimeField('发布时间', blank=True, null=True)
    
    is_top = models.BooleanField('是否置顶', default=False)
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    extra_data = models.JSONField('额外数据', default=dict, blank=True)
    
    created_by = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='created_notifications', verbose_name='创建人', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '通知'
        verbose_name_plural = '通知'
        ordering = ['-is_top', '-sort_order', '-created_at']
        indexes = [
            models.Index(fields=['type', 'is_publish']),
            models.Index(fields=['publish_time']),
        ]

    def __str__(self):
        return self.title


class UserNotification(models.Model):
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='user_notifications', verbose_name='用户')
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='user_notifications', verbose_name='通知')
    
    is_read = models.BooleanField('是否已读', default=False)
    read_at = models.DateTimeField('阅读时间', blank=True, null=True)
    
    is_deleted = models.BooleanField('是否删除', default=False)
    deleted_at = models.DateTimeField('删除时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '用户通知'
        verbose_name_plural = '用户通知'
        unique_together = ['user', 'notification']
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', 'is_deleted']),
        ]

    def __str__(self):
        return f'{self.user.phone} - {self.notification.title}'


class Device(models.Model):
    class DeviceType(models.TextChoices):
        IOS = 'ios', 'iOS'
        ANDROID = 'android', 'Android'
        MINI_PROGRAM = 'mini_program', '小程序'
        WEB = 'web', '网页'
        OTHER = 'other', '其他'

    class PushStatus(models.TextChoices):
        ENABLED = 'enabled', '已开启'
        DISABLED = 'disabled', '已关闭'
        UNKNOWN = 'unknown', '未知'

    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='devices', verbose_name='用户', blank=True, null=True)
    
    device_id = models.CharField('设备ID', max_length=100, unique=True)
    device_type = models.CharField('设备类型', max_length=20, choices=DeviceType.choices, default=DeviceType.OTHER)
    device_name = models.CharField('设备名称', max_length=100, blank=True)
    device_model = models.CharField('设备型号', max_length=100, blank=True)
    
    os_version = models.CharField('系统版本', max_length=50, blank=True)
    app_version = models.CharField('应用版本', max_length=50, blank=True)
    
    push_token = models.CharField('推送Token', max_length=200, blank=True, null=True)
    push_status = models.CharField('推送状态', max_length=20, choices=PushStatus.choices, default=PushStatus.UNKNOWN)
    
    is_active = models.BooleanField('是否活跃', default=True)
    last_active_at = models.DateTimeField('最后活跃时间', default=timezone.now)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '设备'
        verbose_name_plural = '设备'
        ordering = ['-last_active_at']
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['push_status', 'push_token']),
        ]

    def __str__(self):
        return f'{self.device_name or "未知"} - {self.get_device_type_display()}'


class PushMessage(models.Model):
    class PushType(models.TextChoices):
        NOTIFICATION = 'notification', '通知'
        MESSAGE = 'message', '消息'
        SILENT = 'silent', '静默推送'

    class PushStatus(models.TextChoices):
        PENDING = 'pending', '待发送'
        SENDING = 'sending', '发送中'
        SUCCESS = 'success', '发送成功'
        FAILED = 'failed', '发送失败'

    title = models.CharField('推送标题', max_length=200)
    content = models.TextField('推送内容', max_length=500, blank=True)
    
    type = models.CharField('推送类型', max_length=20, choices=PushType.choices, default=PushType.NOTIFICATION)
    status = models.CharField('发送状态', max_length=20, choices=PushStatus.choices, default=PushStatus.PENDING)
    
    target_users = models.ManyToManyField('user.User', related_name='push_messages', verbose_name='目标用户', blank=True)
    target_devices = models.ManyToManyField(Device, related_name='push_messages', verbose_name='目标设备', blank=True)
    
    extra_data = models.JSONField('额外数据', default=dict, blank=True)
    ios_badge = models.PositiveIntegerField('iOS角标数量', default=0)
    sound = models.CharField('声音', max_length=50, blank=True)
    
    scheduled_at = models.DateTimeField('定时发送时间', blank=True, null=True)
    sent_at = models.DateTimeField('发送时间', blank=True, null=True)
    
    success_count = models.PositiveIntegerField('成功数量', default=0)
    fail_count = models.PositiveIntegerField('失败数量', default=0)
    error_message = models.TextField('错误信息', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '推送消息'
        verbose_name_plural = '推送消息'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'scheduled_at']),
        ]

    def __str__(self):
        return self.title


class SMSMessage(models.Model):
    class SMSType(models.TextChoices):
        VERIFICATION = 'verification', '验证码'
        ORDER = 'order', '订单通知'
        PROMOTION = 'promotion', '营销短信'
        REMINDER = 'reminder', '提醒短信'

    class SMSStatus(models.TextChoices):
        PENDING = 'pending', '待发送'
        SENDING = 'sending', '发送中'
        SUCCESS = 'success', '发送成功'
        FAILED = 'failed', '发送失败'

    phone = models.CharField('手机号', max_length=11)
    type = models.CharField('短信类型', max_length=20, choices=SMSType.choices, default=SMSType.VERIFICATION)
    
    template_code = models.CharField('模板代码', max_length=50, blank=True)
    template_params = models.JSONField('模板参数', default=dict, blank=True)
    
    content = models.TextField('短信内容', max_length=500)
    
    status = models.CharField('发送状态', max_length=20, choices=SMSStatus.choices, default=SMSStatus.PENDING)
    
    provider = models.CharField('短信服务商', max_length=50, blank=True)
    provider_message_id = models.CharField('服务商消息ID', max_length=100, blank=True, null=True)
    
    error_message = models.CharField('错误信息', max_length=200, blank=True, null=True)
    
    sent_at = models.DateTimeField('发送时间', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '短信记录'
        verbose_name_plural = '短信记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['phone', '-created_at']),
            models.Index(fields=['type', 'status']),
        ]

    def __str__(self):
        return f'{self.phone} - {self.get_type_display()}'


class VerificationCode(models.Model):
    class CodeType(models.TextChoices):
        LOGIN = 'login', '登录'
        REGISTER = 'register', '注册'
        RESET_PASSWORD = 'reset_password', '重置密码'
        BIND_PHONE = 'bind_phone', '绑定手机'
        OTHER = 'other', '其他'

    phone = models.CharField('手机号', max_length=11)
    code = models.CharField('验证码', max_length=10)
    type = models.CharField('类型', max_length=20, choices=CodeType.choices, default=CodeType.LOGIN)
    
    is_used = models.BooleanField('是否已使用', default=False)
    used_at = models.DateTimeField('使用时间', blank=True, null=True)
    
    expires_at = models.DateTimeField('过期时间')
    
    ip_address = models.GenericIPAddressField('请求IP', blank=True, null=True)
    device_id = models.CharField('设备ID', max_length=100, blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '验证码'
        verbose_name_plural = '验证码'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['phone', 'type', '-created_at']),
        ]

    def __str__(self):
        return f'{self.phone} - {self.code}'

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at
