from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        if not phone:
            raise ValueError('用户必须有手机号')
        
        extra_fields.setdefault('is_active', True)
        user = self.model(phone=phone, **extra_fields)
        
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('user_type', User.UserType.ADMIN)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('超级用户必须设置is_staff=True')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('超级用户必须设置is_superuser=True')
        
        return self.create_user(phone, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class UserType(models.TextChoices):
        CUSTOMER = 'customer', '普通用户'
        MERCHANT = 'merchant', '商家'
        ADMIN = 'admin', '管理员'
        DELIVERY = 'delivery', '配送员'

    class Gender(models.TextChoices):
        MALE = 'male', '男'
        FEMALE = 'female', '女'
        UNKNOWN = 'unknown', '未知'

    phone = models.CharField('手机号', max_length=11, unique=True)
    email = models.EmailField('邮箱', blank=True, null=True)
    nickname = models.CharField('昵称', max_length=50, blank=True)
    avatar = models.ImageField('头像', upload_to='avatars/', blank=True, null=True)
    gender = models.CharField('性别', max_length=10, choices=Gender.choices, default=Gender.UNKNOWN)
    birthday = models.DateField('生日', blank=True, null=True)
    
    user_type = models.CharField('用户类型', max_length=20, choices=UserType.choices, default=UserType.CUSTOMER)
    
    openid = models.CharField('微信OpenID', max_length=100, blank=True, null=True, unique=True)
    unionid = models.CharField('微信UnionID', max_length=100, blank=True, null=True)
    
    is_staff = models.BooleanField('是否员工', default=False)
    is_active = models.BooleanField('是否激活', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    objects = UserManager()

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'
        ordering = ['-created_at']

    def __str__(self):
        return self.phone

    @property
    def full_name(self):
        return self.nickname or self.phone


class UserAddress(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses', verbose_name='用户')
    name = models.CharField('收货人姓名', max_length=50)
    phone = models.CharField('收货人电话', max_length=11)
    province = models.CharField('省份', max_length=50)
    city = models.CharField('城市', max_length=50)
    district = models.CharField('区/县', max_length=50)
    address = models.CharField('详细地址', max_length=200)
    latitude = models.DecimalField('纬度', max_digits=10, decimal_places=7, blank=True, null=True)
    longitude = models.DecimalField('经度', max_digits=10, decimal_places=7, blank=True, null=True)
    tag = models.CharField('标签', max_length=20, blank=True, help_text='如：家、公司')
    is_default = models.BooleanField('是否默认', default=False)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户地址'
        verbose_name_plural = '用户地址'
        ordering = ['-is_default', '-created_at']

    def __str__(self):
        return f'{self.name} - {self.province}{self.city}{self.district}{self.address}'


class MemberLevel(models.Model):
    name = models.CharField('等级名称', max_length=50)
    level = models.PositiveIntegerField('等级值', unique=True)
    min_points = models.PositiveIntegerField('最低积分')
    discount = models.DecimalField('折扣率', max_digits=5, decimal_places=2, validators=[MinValueValidator(0.01), MaxValueValidator(1.00)], help_text='0.90表示9折')
    description = models.TextField('等级描述', blank=True)
    icon = models.ImageField('等级图标', upload_to='member_icons/', blank=True, null=True)
    benefits = models.JSONField('权益列表', default=list, blank=True, help_text='如：["生日礼包", "优先客服"]')
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '会员等级'
        verbose_name_plural = '会员等级'
        ordering = ['level']

    def __str__(self):
        return self.name


class MemberProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='member_profile', verbose_name='用户')
    level = models.ForeignKey(MemberLevel, on_delete=models.PROTECT, related_name='members', verbose_name='会员等级')
    total_points = models.PositiveIntegerField('总积分', default=0)
    available_points = models.PositiveIntegerField('可用积分', default=0)
    total_spent = models.DecimalField('累计消费', max_digits=12, decimal_places=2, default=0.00)
    order_count = models.PositiveIntegerField('订单数量', default=0)
    join_date = models.DateTimeField('入会时间', default=timezone.now)
    last_active = models.DateTimeField('最后活跃时间', blank=True, null=True)
    preferences = models.JSONField('用户偏好', default=dict, blank=True, help_text='存储用户的口味偏好、历史浏览等')

    class Meta:
        verbose_name = '会员资料'
        verbose_name_plural = '会员资料'
        ordering = ['-total_spent']

    def __str__(self):
        return f'{self.user.phone} - {self.level.name}'

    def add_points(self, points, reason=''):
        from .models import PointTransaction
        self.total_points += points
        self.available_points += points
        self.save()
        PointTransaction.objects.create(
            user=self.user,
            points=points,
            type=PointTransaction.TransactionType.EARN,
            reason=reason
        )

    def consume_points(self, points, reason=''):
        from .models import PointTransaction
        if self.available_points >= points:
            self.available_points -= points
            self.save()
            PointTransaction.objects.create(
                user=self.user,
                points=-points,
                type=PointTransaction.TransactionType.CONSUME,
                reason=reason
            )
            return True
        return False


class PointTransaction(models.Model):
    class TransactionType(models.TextChoices):
        EARN = 'earn', '获得积分'
        CONSUME = 'consume', '消耗积分'
        EXPIRE = 'expire', '积分过期'
        ADJUST = 'adjust', '积分调整'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='point_transactions', verbose_name='用户')
    points = models.IntegerField('积分数量')
    type = models.CharField('交易类型', max_length=20, choices=TransactionType.choices)
    reason = models.CharField('原因', max_length=200, blank=True)
    order_no = models.CharField('关联订单号', max_length=50, blank=True, null=True)
    expired_at = models.DateTimeField('过期时间', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '积分交易记录'
        verbose_name_plural = '积分交易记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.phone} - {self.get_type_display()} - {self.points}'


class UserPreference(models.Model):
    class PreferenceType(models.TextChoices):
        TASTE = 'taste', '口味偏好'
        DIETARY = 'dietary', '饮食限制'
        ALLERGY = 'allergy', '过敏原'
        CUISINE = 'cuisine', '菜系偏好'
        PRICE = 'price', '价格区间'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='preferences', verbose_name='用户')
    type = models.CharField('偏好类型', max_length=20, choices=PreferenceType.choices)
    value = models.CharField('偏好值', max_length=100)
    weight = models.DecimalField('权重', max_digits=3, decimal_places=2, default=1.00, validators=[MinValueValidator(0.01), MaxValueValidator(5.00)])
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户偏好'
        verbose_name_plural = '用户偏好'
        unique_together = ['user', 'type', 'value']
        ordering = ['type', '-weight']

    def __str__(self):
        return f'{self.user.phone} - {self.get_type_display()}: {self.value}'


class Review(models.Model):
    class Rating(models.IntegerChoices):
        ONE = 1, '1星'
        TWO = 2, '2星'
        THREE = 3, '3星'
        FOUR = 4, '4星'
        FIVE = 5, '5星'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews', verbose_name='用户')
    order = models.OneToOneField('order.Order', on_delete=models.CASCADE, related_name='review', verbose_name='订单')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='reviews', verbose_name='商家')
    
    overall_rating = models.PositiveSmallIntegerField('整体评分', choices=Rating.choices)
    taste_rating = models.PositiveSmallIntegerField('口味评分', choices=Rating.choices, blank=True, null=True)
    service_rating = models.PositiveSmallIntegerField('服务评分', choices=Rating.choices, blank=True, null=True)
    delivery_rating = models.PositiveSmallIntegerField('配送评分', choices=Rating.choices, blank=True, null=True)
    
    content = models.TextField('评价内容', max_length=1000, blank=True)
    images = models.JSONField('图片列表', default=list, blank=True)
    
    is_anonymous = models.BooleanField('是否匿名', default=False)
    is_hidden = models.BooleanField('是否隐藏', default=False)
    
    reply_content = models.TextField('商家回复', max_length=500, blank=True)
    reply_at = models.DateTimeField('回复时间', blank=True, null=True)
    
    likes_count = models.PositiveIntegerField('点赞数', default=0)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户评价'
        verbose_name_plural = '用户评价'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.phone} - {self.restaurant.name} - {self.overall_rating}星'


class ReviewLike(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='likes', verbose_name='评价')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='review_likes', verbose_name='用户')
    created_at = models.DateTimeField('点赞时间', default=timezone.now)

    class Meta:
        verbose_name = '评价点赞'
        verbose_name_plural = '评价点赞'
        unique_together = ['review', 'user']
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.phone} 点赞了 {self.review.id}'


class SocialShare(models.Model):
    class Platform(models.TextChoices):
        WECHAT_FRIEND = 'wechat_friend', '微信好友'
        WECHAT_MOMENTS = 'wechat_moments', '微信朋友圈'
        QQ = 'qq', 'QQ'
        QZONE = 'qzone', 'QQ空间'
        WEIBO = 'weibo', '微博'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shares', verbose_name='用户')
    platform = models.CharField('分享平台', max_length=30, choices=Platform.choices)
    
    share_type = models.CharField('分享类型', max_length=50, blank=True, help_text='如：order, restaurant, dish')
    target_id = models.PositiveIntegerField('目标ID', blank=True, null=True)
    
    share_content = models.TextField('分享内容', blank=True)
    share_image = models.URLField('分享图片', blank=True, null=True)
    share_url = models.URLField('分享链接', blank=True, null=True)
    
    views_count = models.PositiveIntegerField('浏览次数', default=0)
    clicks_count = models.PositiveIntegerField('点击次数', default=0)
    conversions_count = models.PositiveIntegerField('转化次数', default=0)
    
    created_at = models.DateTimeField('分享时间', default=timezone.now)

    class Meta:
        verbose_name = '社交分享'
        verbose_name_plural = '社交分享'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.phone} - {self.get_platform_display()}'
