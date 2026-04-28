import re
from decimal import Decimal, InvalidOperation
from datetime import datetime, date
from typing import Any, Optional, List, Dict, Union
from uuid import UUID
from django.utils import timezone
from django.core.validators import validate_email as django_validate_email
from django.core.exceptions import ValidationError as DjangoValidationError
from .exceptions import ValidationException


class BaseValidator:
    @classmethod
    def validate(cls, value: Any, field_name: str = 'value') -> Any:
        raise NotImplementedError
    
    @classmethod
    def is_valid(cls, value: Any) -> bool:
        try:
            cls.validate(value)
            return True
        except ValidationException:
            return False


class OrderIdValidator(BaseValidator):
    ORDER_ID_PATTERN = re.compile(r'^ORD[A-Z0-9]{12,20}$')
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'order_id') -> str:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip().upper()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if len(value) > 32:
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})
        
        if not cls.ORDER_ID_PATTERN.match(value):
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})
        
        return value


class UserIdValidator(BaseValidator):
    @classmethod
    def validate(cls, value: Any, field_name: str = 'user_id') -> int:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            user_id = int(value)
        except (TypeError, ValueError):
            raise ValidationException(f'{field_name} 必须是有效的整数', {field_name: ['必须是有效的整数']})
        
        if user_id <= 0:
            raise ValidationException(f'{field_name} 必须大于0', {field_name: ['必须大于0']})
        
        if user_id > 9223372036854775807:
            raise ValidationException(f'{field_name} 超出有效范围', {field_name: ['超出有效范围']})
        
        return user_id


class DishIdValidator(BaseValidator):
    @classmethod
    def validate(cls, value: Any, field_name: str = 'dish_id') -> int:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            dish_id = int(value)
        except (TypeError, ValueError):
            raise ValidationException(f'{field_name} 必须是有效的整数', {field_name: ['必须是有效的整数']})
        
        if dish_id <= 0:
            raise ValidationException(f'{field_name} 必须大于0', {field_name: ['必须大于0']})
        
        return dish_id


class RestaurantIdValidator(BaseValidator):
    @classmethod
    def validate(cls, value: Any, field_name: str = 'restaurant_id') -> int:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            restaurant_id = int(value)
        except (TypeError, ValueError):
            raise ValidationException(f'{field_name} 必须是有效的整数', {field_name: ['必须是有效的整数']})
        
        if restaurant_id <= 0:
            raise ValidationException(f'{field_name} 必须大于0', {field_name: ['必须大于0']})
        
        return restaurant_id


class QuantityValidator(BaseValidator):
    MIN_QUANTITY = 1
    MAX_QUANTITY = 100
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'quantity', 
                 min_quantity: int = None, max_quantity: int = None) -> int:
        min_qty = min_quantity if min_quantity is not None else cls.MIN_QUANTITY
        max_qty = max_quantity if max_quantity is not None else cls.MAX_QUANTITY
        
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            quantity = int(value)
        except (TypeError, ValueError):
            raise ValidationException(f'{field_name} 必须是有效的整数', {field_name: ['必须是有效的整数']})
        
        if quantity < min_qty:
            raise ValidationException(f'{field_name} 不能小于 {min_qty}', {field_name: [f'不能小于 {min_qty}']})
        
        if quantity > max_qty:
            raise ValidationException(f'{field_name} 不能大于 {max_qty}', {field_name: [f'不能大于 {max_qty}']})
        
        return quantity


class AmountValidator(BaseValidator):
    MIN_AMOUNT = Decimal('0.00')
    MAX_AMOUNT = Decimal('1000000.00')
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'amount',
                 min_amount: Decimal = None, max_amount: Decimal = None,
                 allow_zero: bool = False) -> Decimal:
        min_amt = min_amount if min_amount is not None else cls.MIN_AMOUNT
        max_amt = max_amount if max_amount is not None else cls.MAX_AMOUNT
        
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            amount = Decimal(str(value))
        except (TypeError, ValueError, InvalidOperation):
            raise ValidationException(f'{field_name} 必须是有效的金额', {field_name: ['必须是有效的金额']})
        
        scaled = amount.scaleb(-2)
        if scaled.to_integral_value() != scaled:
            raise ValidationException(f'{field_name} 最多只能有2位小数', {field_name: ['最多只能有2位小数']})
        
        if not allow_zero and amount <= min_amt:
            raise ValidationException(f'{field_name} 必须大于0', {field_name: ['必须大于0']})
        
        if amount < min_amt:
            raise ValidationException(f'{field_name} 不能小于 {min_amt}', {field_name: [f'不能小于 {min_amt}']})
        
        if amount > max_amt:
            raise ValidationException(f'{field_name} 不能大于 {max_amt}', {field_name: [f'不能大于 {max_amt}']})
        
        return amount


class PointsValidator(BaseValidator):
    MIN_POINTS = 0
    MAX_POINTS = 1000000000
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'points',
                 min_points: int = None, max_points: int = None,
                 allow_zero: bool = True) -> int:
        min_pts = min_points if min_points is not None else cls.MIN_POINTS
        max_pts = max_points if max_points is not None else cls.MAX_POINTS
        
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    raise ValueError
            points = int(value)
        except (TypeError, ValueError):
            raise ValidationException(f'{field_name} 必须是有效的整数', {field_name: ['必须是有效的整数']})
        
        if not allow_zero and points <= 0:
            raise ValidationException(f'{field_name} 必须大于0', {field_name: ['必须大于0']})
        
        if points < min_pts:
            raise ValidationException(f'{field_name} 不能小于 {min_pts}', {field_name: [f'不能小于 {min_pts}']})
        
        if points > max_pts:
            raise ValidationException(f'{field_name} 不能大于 {max_pts}', {field_name: [f'不能大于 {max_pts}']})
        
        return points


class PhoneValidator(BaseValidator):
    PHONE_PATTERN = re.compile(r'^1[3-9]\d{9}$')
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'phone') -> str:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = value.replace('-', '').replace(' ', '').replace('+86', '')
        
        if not cls.PHONE_PATTERN.match(value):
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})
        
        return value


class EmailValidator(BaseValidator):
    @classmethod
    def validate(cls, value: Any, field_name: str = 'email') -> str:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if len(value) > 254:
            raise ValidationException(f'{field_name} 过长', {field_name: ['过长']})
        
        try:
            django_validate_email(value)
        except DjangoValidationError:
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})
        
        return value


class SmsCodeValidator(BaseValidator):
    SMS_CODE_PATTERN = re.compile(r'^\d{4,6}$')
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'sms_code') -> str:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if not cls.SMS_CODE_PATTERN.match(value):
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})
        
        return value


class PasswordValidator(BaseValidator):
    MIN_LENGTH = 8
    MAX_LENGTH = 128
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'password',
                 min_length: int = None, max_length: int = None) -> str:
        min_len = min_length if min_length is not None else cls.MIN_LENGTH
        max_len = max_length if max_length is not None else cls.MAX_LENGTH
        
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value)
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if len(value) < min_len:
            raise ValidationException(f'{field_name} 至少需要 {min_len} 个字符', {field_name: [f'至少需要 {min_len} 个字符']})
        
        if len(value) > max_len:
            raise ValidationException(f'{field_name} 不能超过 {max_len} 个字符', {field_name: [f'不能超过 {max_len} 个字符']})
        
        if not re.search(r'[A-Z]', value) and not re.search(r'[a-z]', value):
            raise ValidationException(f'{field_name} 必须包含字母', {field_name: ['必须包含字母']})
        
        if not re.search(r'\d', value):
            raise ValidationException(f'{field_name} 必须包含数字', {field_name: ['必须包含数字']})
        
        common_passwords = {
            'password', 'password123', '12345678', '87654321',
            'qwertyui', 'asdfghjk', 'zxcvbnm,', 'admin123',
            'test1234', 'user1234', 'love1234', 'abc12345'
        }
        
        if value.lower() in common_passwords:
            raise ValidationException(f'{field_name} 太简单，请使用更强的密码', {field_name: ['太简单，请使用更强的密码']})
        
        return value


class UsernameValidator(BaseValidator):
    MIN_LENGTH = 2
    MAX_LENGTH = 50
    USERNAME_PATTERN = re.compile(r'^[a-zA-Z0-9_\u4e00-\u9fa5]+$')
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'username',
                 min_length: int = None, max_length: int = None) -> str:
        min_len = min_length if min_length is not None else cls.MIN_LENGTH
        max_len = max_length if max_length is not None else cls.MAX_LENGTH
        
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if len(value) < min_len:
            raise ValidationException(f'{field_name} 至少需要 {min_len} 个字符', {field_name: [f'至少需要 {min_len} 个字符']})
        
        if len(value) > max_len:
            raise ValidationException(f'{field_name} 不能超过 {max_len} 个字符', {field_name: [f'不能超过 {max_len} 个字符']})
        
        if not cls.USERNAME_PATTERN.match(value):
            raise ValidationException(f'{field_name} 只能包含字母、数字、下划线和中文', {field_name: ['只能包含字母、数字、下划线和中文']})
        
        return value


class DateValidator(BaseValidator):
    DATE_FORMATS = ['%Y-%m-%d', '%Y/%m/%d', '%Y%m%d']
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'date',
                 allow_future: bool = True, allow_past: bool = True) -> date:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if isinstance(value, date):
            result = value
        elif isinstance(value, datetime):
            result = value.date()
        else:
            value_str = str(value).strip()
            if not value_str:
                raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
            
            result = None
            for fmt in cls.DATE_FORMATS:
                try:
                    result = datetime.strptime(value_str, fmt).date()
                    break
                except ValueError:
                    continue
            
            if result is None:
                raise ValidationException(f'{field_name} 格式无效，请使用 YYYY-MM-DD 格式', {field_name: ['格式无效，请使用 YYYY-MM-DD 格式']})
        
        today = timezone.localdate()
        
        if not allow_future and result > today:
            raise ValidationException(f'{field_name} 不能是未来日期', {field_name: ['不能是未来日期']})
        
        if not allow_past and result < today:
            raise ValidationException(f'{field_name} 不能是过去日期', {field_name: ['不能是过去日期']})
        
        return result


class UUIDValidator(BaseValidator):
    @classmethod
    def validate(cls, value: Any, field_name: str = 'uuid') -> UUID:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if isinstance(value, UUID):
            return value
        
        value_str = str(value).strip()
        
        if not value_str:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        try:
            return UUID(value_str)
        except (ValueError, AttributeError):
            raise ValidationException(f'{field_name} 格式无效', {field_name: ['格式无效']})


class PageValidator(BaseValidator):
    MIN_PAGE = 1
    MIN_PAGE_SIZE = 1
    MAX_PAGE_SIZE = 100
    
    @classmethod
    def validate_page(cls, value: Any, field_name: str = 'page') -> int:
        if value is None:
            return cls.MIN_PAGE
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    return cls.MIN_PAGE
            page = int(value)
        except (TypeError, ValueError):
            return cls.MIN_PAGE
        
        return max(page, cls.MIN_PAGE)
    
    @classmethod
    def validate_page_size(cls, value: Any, field_name: str = 'page_size',
                           default: int = 20, max_size: int = None) -> int:
        max_s = max_size if max_size is not None else cls.MAX_PAGE_SIZE
        
        if value is None:
            return default
        
        try:
            if isinstance(value, str):
                value = value.strip()
                if not value:
                    return default
            page_size = int(value)
        except (TypeError, ValueError):
            return default
        
        if page_size < cls.MIN_PAGE_SIZE:
            return cls.MIN_PAGE_SIZE
        
        if page_size > max_s:
            return max_s
        
        return page_size


class OrderStatusValidator(BaseValidator):
    VALID_STATUSES = {
        'pending', 'paid', 'preparing', 'ready', 'delivering',
        'completed', 'cancelled', 'refunded', 'failed'
    }
    
    @classmethod
    def validate(cls, value: Any, field_name: str = 'status') -> str:
        if value is None:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        value = str(value).strip().lower()
        
        if not value:
            raise ValidationException(f'{field_name} 不能为空', {field_name: ['不能为空']})
        
        if value not in cls.VALID_STATUSES:
            raise ValidationException(
                f'{field_name} 无效，有效值: {", ".join(cls.VALID_STATUSES)}',
                {field_name: ['无效状态']}
            )
        
        return value


def validate_order_params(order_id: Any = None, user_id: Any = None, 
                          restaurant_id: Any = None) -> Dict[str, Any]:
    result = {}
    
    if order_id is not None:
        result['order_id'] = OrderIdValidator.validate(order_id)
    
    if user_id is not None:
        result['user_id'] = UserIdValidator.validate(user_id)
    
    if restaurant_id is not None:
        result['restaurant_id'] = RestaurantIdValidator.validate(restaurant_id)
    
    return result


def sanitize_string(value: Any, max_length: int = 255, 
                    allow_html: bool = False, strip: bool = True) -> str:
    if value is None:
        return ''
    
    result = str(value)
    
    if strip:
        result = result.strip()
    
    if not allow_html:
        result = re.sub(r'<[^>]+>', '', result)
    
    if max_length and len(result) > max_length:
        result = result[:max_length]
    
    return result


def sanitize_sql_identifier(value: str) -> str:
    if value is None:
        return ''
    
    value = str(value).strip()
    
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', value):
        raise ValidationException('无效的标识符', {'identifier': ['格式无效']})
    
    return value


def validate_and_sanitize_dict(data: Dict[str, Any], 
                                rules: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    result = {}
    errors = {}
    
    for field, rule in rules.items():
        value = data.get(field)
        validator = rule.get('validator')
        required = rule.get('required', False)
        default = rule.get('default')
        
        if value is None:
            if required:
                errors[field] = ['不能为空']
            elif default is not None:
                result[field] = default
            continue
        
        try:
            if validator:
                if isinstance(validator, type) and issubclass(validator, BaseValidator):
                    validated_value = validator.validate(value, field)
                else:
                    validated_value = validator(value)
            else:
                validated_value = value
            
            result[field] = validated_value
            
        except ValidationException as e:
            errors[field] = [e.message]
        except Exception as e:
            errors[field] = [str(e)]
    
    if errors:
        raise ValidationException('数据验证失败', field_errors=errors)
    
    return result
