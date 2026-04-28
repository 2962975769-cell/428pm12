from django.db import models
from django.utils import timezone
from django.contrib.auth.models import Permission, Group


class AdminUser(models.Model):
    class Role(models.TextChoices):
        SUPER_ADMIN = 'super_admin', '超级管理员'
        PLATFORM_ADMIN = 'platform_admin', '平台管理员'
        OPERATOR = 'operator', '运营人员'
        FINANCE = 'finance', '财务人员'
        CUSTOMER_SERVICE = 'customer_service', '客服人员'
        AUDITOR = 'auditor', '审核人员'

    user = models.OneToOneField('user.User', on_delete=models.CASCADE, related_name='admin_profile', verbose_name='用户')
    role = models.CharField('角色', max_length=30, choices=Role.choices, default=Role.OPERATOR)
    
    real_name = models.CharField('真实姓名', max_length=50, blank=True)
    employee_id = models.CharField('工号', max_length=50, blank=True, null=True, unique=True)
    department = models.CharField('部门', max_length=50, blank=True)
    
    permissions = models.ManyToManyField(Permission, related_name='admin_users', verbose_name='权限', blank=True)
    groups = models.ManyToManyField(Group, related_name='admin_users', verbose_name='权限组', blank=True)
    
    is_active = models.BooleanField('是否启用', default=True)
    last_login_ip = models.GenericIPAddressField('最后登录IP', blank=True, null=True)
    last_login_at = models.DateTimeField('最后登录时间', blank=True, null=True)
    
    created_by = models.ForeignKey('self', on_delete=models.SET_NULL, related_name='created_admins', verbose_name='创建人', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '管理员'
        verbose_name_plural = '管理员'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.real_name or self.user.phone} - {self.get_role_display()}'


class RolePermission(models.Model):
    role = models.CharField('角色', max_length=30, choices=AdminUser.Role.choices, unique=True)
    name = models.CharField('角色名称', max_length=50)
    description = models.TextField('角色描述', blank=True)
    
    permissions = models.JSONField('权限列表', default=list, help_text='存储该角色拥有的权限代码列表')
    
    is_system = models.BooleanField('是否系统角色', default=False)
    is_active = models.BooleanField('是否启用', default=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '角色权限配置'
        verbose_name_plural = '角色权限配置'
        ordering = ['role']

    def __str__(self):
        return self.name


class OperationLog(models.Model):
    class OperationType(models.TextChoices):
        CREATE = 'create', '创建'
        UPDATE = 'update', '更新'
        DELETE = 'delete', '删除'
        QUERY = 'query', '查询'
        LOGIN = 'login', '登录'
        LOGOUT = 'logout', '登出'
        APPROVE = 'approve', '审核通过'
        REJECT = 'reject', '审核拒绝'
        SUSPEND = 'suspend', '暂停'
        ACTIVATE = 'activate', '激活'
        EXPORT = 'export', '导出'
        IMPORT = 'import', '导入'

    admin = models.ForeignKey(AdminUser, on_delete=models.SET_NULL, related_name='operation_logs', verbose_name='操作人', blank=True, null=True)
    user_phone = models.CharField('用户手机号', max_length=11, blank=True)
    user_name = models.CharField('用户姓名', max_length=50, blank=True)
    
    operation_type = models.CharField('操作类型', max_length=30, choices=OperationType.choices)
    module = models.CharField('操作模块', max_length=50, blank=True)
    
    target_type = models.CharField('目标类型', max_length=50, blank=True, help_text='如：User, Restaurant, Order')
    target_id = models.PositiveIntegerField('目标ID', blank=True, null=True)
    target_name = models.CharField('目标名称', max_length=200, blank=True)
    
    description = models.CharField('操作描述', max_length=500, blank=True)
    detail = models.JSONField('操作详情', default=dict, blank=True)
    
    ip_address = models.GenericIPAddressField('IP地址', blank=True, null=True)
    user_agent = models.CharField('用户代理', max_length=500, blank=True)
    
    is_suspicious = models.BooleanField('是否可疑操作', default=False)
    risk_level = models.CharField('风险等级', max_length=20, blank=True, choices=[('low', '低'), ('medium', '中'), ('high', '高')])
    
    created_at = models.DateTimeField('操作时间', default=timezone.now, db_index=True)

    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['admin', '-created_at']),
            models.Index(fields=['operation_type', '-created_at']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f'{self.user_name or "未知"} - {self.get_operation_type_display()}'


class RiskControlRule(models.Model):
    class RuleType(models.TextChoices):
        ORDER_FREQUENCY = 'order_frequency', '下单频率限制'
        PAYMENT_FAILURE = 'payment_failure', '支付失败限制'
        IP_BLOCK = 'ip_block', 'IP黑名单'
        USER_BLOCK = 'user_block', '用户黑名单'
        SUSPICIOUS_ORDER = 'suspicious_order', '可疑订单检测'
        FRAUD_DETECTION = 'fraud_detection', '欺诈检测'

    name = models.CharField('规则名称', max_length=100)
    rule_type = models.CharField('规则类型', max_length=30, choices=RuleType.choices)
    
    description = models.TextField('规则描述', blank=True)
    
    conditions = models.JSONField('规则条件', default=dict, help_text='存储规则的条件配置')
    actions = models.JSONField('触发动作', default=dict, help_text='存储触发规则后的动作配置')
    
    threshold_value = models.DecimalField('阈值', max_digits=10, decimal_places=2, blank=True, null=True)
    time_window = models.PositiveIntegerField('时间窗口(分钟)', blank=True, null=True, help_text='检测的时间范围')
    
    severity = models.CharField('严重程度', max_length=20, choices=[('low', '低'), ('medium', '中'), ('high', '高')], default='medium')
    
    is_active = models.BooleanField('是否启用', default=True)
    is_system = models.BooleanField('是否系统规则', default=False)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '风控规则'
        verbose_name_plural = '风控规则'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class RiskEvent(models.Model):
    class EventStatus(models.TextChoices):
        PENDING = 'pending', '待处理'
        REVIEWING = 'reviewing', '审核中'
        CONFIRMED = 'confirmed', '已确认'
        DISMISSED = 'dismissed', '已忽略'
        RESOLVED = 'resolved', '已处理'

    rule = models.ForeignKey(RiskControlRule, on_delete=models.SET_NULL, related_name='events', verbose_name='触发规则', blank=True, null=True)
    event_type = models.CharField('事件类型', max_length=50)
    
    user = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='risk_events', verbose_name='关联用户', blank=True, null=True)
    order = models.ForeignKey('order.Order', on_delete=models.SET_NULL, related_name='risk_events', verbose_name='关联订单', blank=True, null=True)
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.SET_NULL, related_name='risk_events', verbose_name='关联商家', blank=True, null=True)
    
    ip_address = models.GenericIPAddressField('IP地址', blank=True, null=True)
    device_id = models.CharField('设备ID', max_length=100, blank=True, null=True)
    
    event_data = models.JSONField('事件数据', default=dict, blank=True)
    risk_score = models.DecimalField('风险分数', max_digits=5, decimal_places=2, default=0.00)
    
    status = models.CharField('处理状态', max_length=20, choices=EventStatus.choices, default=EventStatus.PENDING)
    handled_by = models.ForeignKey(AdminUser, on_delete=models.SET_NULL, related_name='handled_risk_events', verbose_name='处理人', blank=True, null=True)
    handled_at = models.DateTimeField('处理时间', blank=True, null=True)
    handle_remark = models.TextField('处理备注', blank=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '风险事件'
        verbose_name_plural = '风险事件'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['user', '-created_at']),
        ]

    def __str__(self):
        return f'{self.event_type} - {self.get_status_display()}'


class SystemConfig(models.Model):
    class ConfigType(models.TextChoices):
        GENERAL = 'general', '通用配置'
        PAYMENT = 'payment', '支付配置'
        SHIPPING = 'shipping', '配送配置'
        MARKETING = 'marketing', '营销配置'
        NOTIFICATION = 'notification', '通知配置'
        SECURITY = 'security', '安全配置'

    key = models.CharField('配置键', max_length=100, unique=True)
    name = models.CharField('配置名称', max_length=100)
    config_type = models.CharField('配置类型', max_length=20, choices=ConfigType.choices, default=ConfigType.GENERAL)
    
    value = models.TextField('配置值')
    default_value = models.TextField('默认值', blank=True)
    description = models.TextField('配置描述', blank=True)
    
    is_encrypted = models.BooleanField('是否加密', default=False)
    is_readonly = models.BooleanField('是否只读', default=False)
    
    options = models.JSONField('可选值', default=list, blank=True, help_text='存储下拉选项的配置')
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    updated_by = models.ForeignKey(AdminUser, on_delete=models.SET_NULL, related_name='updated_configs', verbose_name='最后修改人', blank=True, null=True)

    class Meta:
        verbose_name = '系统配置'
        verbose_name_plural = '系统配置'
        ordering = ['config_type', 'key']

    def __str__(self):
        return f'{self.config_type} - {self.key}'


class Partner(models.Model):
    class PartnerType(models.TextChoices):
        DELIVERY = 'delivery', '配送合作'
        PAYMENT = 'payment', '支付合作'
        MARKETING = 'marketing', '营销合作'
        SUPPLIER = 'supplier', '供应商'
        OTHER = 'other', '其他合作'

    class PartnerStatus(models.TextChoices):
        NEGOTIATING = 'negotiating', '洽谈中'
        ACTIVE = 'active', '合作中'
        SUSPENDED = 'suspended', '暂停合作'
        TERMINATED = 'terminated', '已终止'

    name = models.CharField('合作方名称', max_length=100)
    partner_type = models.CharField('合作类型', max_length=20, choices=PartnerType.choices, default=PartnerType.OTHER)
    
    contact_person = models.CharField('联系人', max_length=50, blank=True)
    contact_phone = models.CharField('联系电话', max_length=20, blank=True)
    contact_email = models.EmailField('联系邮箱', blank=True)
    
    address = models.CharField('地址', max_length=200, blank=True)
    
    business_license = models.ImageField('营业执照', upload_to='partners/', blank=True, null=True)
    contract = models.FileField('合作合同', upload_to='partner_contracts/', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=PartnerStatus.choices, default=PartnerStatus.NEGOTIATING)
    
    start_date = models.DateField('合作开始日期', blank=True, null=True)
    end_date = models.DateField('合作结束日期', blank=True, null=True)
    
    terms = models.TextField('合作条款', blank=True)
    commission_rate = models.DecimalField('佣金比例(%)', max_digits=5, decimal_places=2, default=0.00, blank=True, null=True)
    
    config = models.JSONField('合作配置', default=dict, blank=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '生态合作方'
        verbose_name_plural = '生态合作方'
        ordering = ['-created_at']

    def __str__(self):
        return self.name
