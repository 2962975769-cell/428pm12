from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


class MenuCategory(models.Model):
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='menu_categories', verbose_name='商家')
    name = models.CharField('分类名称', max_length=50)
    description = models.CharField('分类描述', max_length=200, blank=True)
    icon = models.ImageField('分类图标', upload_to='menu_icons/', blank=True, null=True)
    sort_order = models.PositiveIntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '菜单分类'
        verbose_name_plural = '菜单分类'
        unique_together = ['restaurant', 'name']
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.restaurant.name} - {self.name}'


class Dish(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = 'available', '上架'
        SOLD_OUT = 'sold_out', '售罄'
        UNAVAILABLE = 'unavailable', '下架'

    class SpiceLevel(models.TextChoices):
        NONE = 'none', '不辣'
        MILD = 'mild', '微辣'
        MEDIUM = 'medium', '中辣'
        SPICY = 'spicy', '特辣'
        EXTRA = 'extra', '变态辣'

    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='dishes', verbose_name='商家')
    category = models.ForeignKey(MenuCategory, on_delete=models.SET_NULL, related_name='dishes', verbose_name='分类', blank=True, null=True)
    
    name = models.CharField('菜品名称', max_length=100)
    description = models.TextField('菜品描述', max_length=500, blank=True)
    image = models.ImageField('主图', upload_to='dishes/', blank=True, null=True)
    images = models.JSONField('图片列表', default=list, blank=True)
    
    price = models.DecimalField('原价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    special_price = models.DecimalField('特价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], blank=True, null=True)
    member_price = models.DecimalField('会员价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], blank=True, null=True)
    
    unit = models.CharField('单位', max_length=20, default='份')
    stock = models.PositiveIntegerField('库存', default=999)
    min_stock_threshold = models.PositiveIntegerField('库存预警阈值', default=10)
    
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    
    is_featured = models.BooleanField('是否推荐', default=False)
    is_new = models.BooleanField('是否新品', default=False)
    is_spicy = models.BooleanField('是否辣', default=False)
    spice_level = models.CharField('辣度', max_length=20, choices=SpiceLevel.choices, default=SpiceLevel.NONE)
    
    tags = models.JSONField('标签', default=list, blank=True, help_text='如：["招牌菜", "热销"]')
    ingredients = models.JSONField('食材列表', default=list, blank=True, help_text='如：["牛肉", "辣椒"]')
    allergens = models.JSONField('过敏原', default=list, blank=True, help_text='如：["花生", "海鲜"]')
    
    calories = models.PositiveIntegerField('热量(千卡)', blank=True, null=True)
    preparation_time = models.PositiveIntegerField('制作时间(分钟)', default=10)
    
    sales_count = models.PositiveIntegerField('销量', default=0)
    rating = models.DecimalField('评分', max_digits=3, decimal_places=1, default=5.0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    review_count = models.PositiveIntegerField('评价数量', default=0)
    
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '菜品'
        verbose_name_plural = '菜品'
        ordering = ['-is_featured', 'sort_order', '-sales_count', '-rating']

    def __str__(self):
        return f'{self.restaurant.name} - {self.name}'

    @property
    def current_price(self):
        if self.special_price:
            return self.special_price
        return self.price

    @property
    def is_low_stock(self):
        return self.stock <= self.min_stock_threshold

    def update_stock(self, quantity):
        self.stock = max(0, self.stock - quantity)
        if self.stock == 0:
            self.status = Dish.Status.SOLD_OUT
        self.save()


class DishOptionGroup(models.Model):
    class SelectionType(models.TextChoices):
        SINGLE = 'single', '单选'
        MULTIPLE = 'multiple', '多选'

    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='option_groups', verbose_name='菜品')
    name = models.CharField('选项组名称', max_length=50, help_text='如：规格、口味、加料')
    selection_type = models.CharField('选择类型', max_length=20, choices=SelectionType.choices, default=SelectionType.SINGLE)
    min_selections = models.PositiveIntegerField('最少选择数', default=1)
    max_selections = models.PositiveIntegerField('最多选择数', default=1)
    is_required = models.BooleanField('是否必填', default=True)
    sort_order = models.PositiveIntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '菜品选项组'
        verbose_name_plural = '菜品选项组'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.dish.name} - {self.name}'


class DishOption(models.Model):
    group = models.ForeignKey(DishOptionGroup, on_delete=models.CASCADE, related_name='options', verbose_name='选项组')
    name = models.CharField('选项名称', max_length=50)
    price_adjustment = models.DecimalField('价格调整', max_digits=10, decimal_places=2, default=0.00, help_text='正数加价，负数减价')
    stock = models.PositiveIntegerField('库存', default=999)
    is_default = models.BooleanField('是否默认选中', default=False)
    sort_order = models.PositiveIntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '菜品选项'
        verbose_name_plural = '菜品选项'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.group.name} - {self.name}'


class DishCombo(models.Model):
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='combos', verbose_name='商家')
    name = models.CharField('套餐名称', max_length=100)
    description = models.TextField('套餐描述', max_length=500, blank=True)
    image = models.ImageField('套餐图片', upload_to='combos/', blank=True, null=True)
    
    price = models.DecimalField('套餐价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    original_price = models.DecimalField('原价', max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    is_active = models.BooleanField('是否启用', default=True)
    sort_order = models.PositiveIntegerField('排序', default=0)
    
    sales_count = models.PositiveIntegerField('销量', default=0)
    rating = models.DecimalField('评分', max_digits=3, decimal_places=1, default=5.0, validators=[MinValueValidator(0), MaxValueValidator(5)])
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '套餐'
        verbose_name_plural = '套餐'
        ordering = ['sort_order', '-sales_count']

    def __str__(self):
        return f'{self.restaurant.name} - {self.name}'


class DishComboItem(models.Model):
    combo = models.ForeignKey(DishCombo, on_delete=models.CASCADE, related_name='items', verbose_name='套餐')
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='combo_items', verbose_name='菜品')
    quantity = models.PositiveIntegerField('数量', default=1)
    sort_order = models.PositiveIntegerField('排序', default=0)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '套餐明细'
        verbose_name_plural = '套餐明细'
        unique_together = ['combo', 'dish']
        ordering = ['sort_order']

    def __str__(self):
        return f'{self.combo.name} - {self.dish.name} x{self.quantity}'


class InventoryAlert(models.Model):
    class AlertType(models.TextChoices):
        LOW_STOCK = 'low_stock', '库存不足'
        OUT_OF_STOCK = 'out_of_stock', '库存为零'

    class Status(models.TextChoices):
        PENDING = 'pending', '待处理'
        ACKNOWLEDGED = 'acknowledged', '已确认'
        RESOLVED = 'resolved', '已解决'

    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='inventory_alerts', verbose_name='菜品')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='inventory_alerts', verbose_name='商家')
    alert_type = models.CharField('告警类型', max_length=20, choices=AlertType.choices)
    current_stock = models.PositiveIntegerField('当前库存')
    threshold = models.PositiveIntegerField('预警阈值')
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.PENDING)
    acknowledged_by = models.ForeignKey('user.User', on_delete=models.SET_NULL, related_name='acknowledged_alerts', verbose_name='确认人', blank=True, null=True)
    acknowledged_at = models.DateTimeField('确认时间', blank=True, null=True)
    resolved_at = models.DateTimeField('解决时间', blank=True, null=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '库存告警'
        verbose_name_plural = '库存告警'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.dish.name} - {self.get_alert_type_display()}'


class DishRecommendation(models.Model):
    class RecommendationType(models.TextChoices):
        POPULAR = 'popular', '人气推荐'
        NEW = 'new', '新品推荐'
        PERSONALIZED = 'personalized', '个性化推荐'
        SEASONAL = 'seasonal', '时令推荐'
        COMBO = 'combo', '套餐推荐'

    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='recommendations', verbose_name='用户', blank=True, null=True)
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='recommendations', verbose_name='菜品')
    recommendation_type = models.CharField('推荐类型', max_length=20, choices=RecommendationType.choices)
    score = models.DecimalField('推荐分数', max_digits=5, decimal_places=2, default=0.00, help_text='分数越高越推荐')
    reason = models.CharField('推荐理由', max_length=200, blank=True)
    is_shown = models.BooleanField('是否已展示', default=False)
    clicked = models.BooleanField('是否点击', default=False)
    created_at = models.DateTimeField('创建时间', default=timezone.now)

    class Meta:
        verbose_name = '菜品推荐'
        verbose_name_plural = '菜品推荐'
        unique_together = ['user', 'dish', 'recommendation_type']
        ordering = ['-score', '-created_at']

    def __str__(self):
        return f'{self.user.phone if self.user else "全局"} - {self.dish.name}'


class UserDishHistory(models.Model):
    user = models.ForeignKey('user.User', on_delete=models.CASCADE, related_name='dish_history', verbose_name='用户')
    dish = models.ForeignKey(Dish, on_delete=models.CASCADE, related_name='user_history', verbose_name='菜品')
    restaurant = models.ForeignKey('restaurant.Restaurant', on_delete=models.CASCADE, related_name='dish_history', verbose_name='商家')
    
    order_count = models.PositiveIntegerField('订购次数', default=0)
    last_ordered_at = models.DateTimeField('最后订购时间', blank=True, null=True)
    
    rating = models.PositiveSmallIntegerField('用户评分', choices=[(i, f'{i}星') for i in range(1, 6)], blank=True, null=True)
    is_favorite = models.BooleanField('是否收藏', default=False)
    
    preferences = models.JSONField('用户偏好记录', default=dict, blank=True, help_text='记录用户对该菜品的偏好选项')
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '用户菜品历史'
        verbose_name_plural = '用户菜品历史'
        unique_together = ['user', 'dish']
        ordering = ['-last_ordered_at', '-order_count']

    def __str__(self):
        return f'{self.user.phone} - {self.dish.name}'
