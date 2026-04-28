from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django.db import DatabaseError, IntegrityError, OperationalError
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
import logging
import traceback

logger = logging.getLogger(__name__)


class BusinessException(Exception):
    def __init__(self, message, code='BUSINESS_ERROR', status_code=400, details=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class ValidationException(BusinessException):
    def __init__(self, message, field_errors=None, code='VALIDATION_ERROR'):
        super().__init__(message, code=code, status_code=400)
        self.field_errors = field_errors or {}


class AuthenticationException(BusinessException):
    def __init__(self, message='认证失败', code='AUTHENTICATION_ERROR'):
        super().__init__(message, code=code, status_code=401)


class AuthorizationException(BusinessException):
    def __init__(self, message='权限不足', code='AUTHORIZATION_ERROR'):
        super().__init__(message, code=code, status_code=403)


class ResourceNotFoundException(BusinessException):
    def __init__(self, message='资源不存在', code='NOT_FOUND'):
        super().__init__(message, code=code, status_code=404)


class RateLimitException(BusinessException):
    def __init__(self, message='请求频率过高，请稍后再试', retry_after=60, code='RATE_LIMIT_EXCEEDED'):
        super().__init__(message, code=code, status_code=429)
        self.retry_after = retry_after


class PaymentException(BusinessException):
    def __init__(self, message, code='PAYMENT_ERROR', details=None):
        super().__init__(message, code=code, status_code=400, details=details)


class InventoryException(BusinessException):
    def __init__(self, message='库存不足', code='INVENTORY_ERROR', details=None):
        super().__init__(message, code=code, status_code=400, details=details)


class PointsException(BusinessException):
    def __init__(self, message, code='POINTS_ERROR'):
        super().__init__(message, code=code, status_code=400)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    
    if response is None:
        if isinstance(exc, BusinessException):
            response = Response(
                {
                    'error': exc.code,
                    'message': exc.message,
                    'details': exc.details,
                },
                status=exc.status_code
            )
        elif isinstance(exc, ValidationError):
            response = Response(
                {
                    'error': 'VALIDATION_ERROR',
                    'message': '数据验证失败',
                    'details': exc.message_dict if hasattr(exc, 'message_dict') else str(exc),
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        elif isinstance(exc, IntegrityError):
            logger.error(f'IntegrityError: {exc}', exc_info=True)
            response = Response(
                {
                    'error': 'INTEGRITY_ERROR',
                    'message': '数据完整性错误',
                },
                status=status.HTTP_409_CONFLICT
            )
        elif isinstance(exc, (DatabaseError, OperationalError)):
            logger.error(f'DatabaseError: {exc}', exc_info=True)
            response = Response(
                {
                    'error': 'DATABASE_ERROR',
                    'message': '数据库操作失败，请稍后重试',
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        elif isinstance(exc, PermissionDenied):
            response = Response(
                {
                    'error': 'PERMISSION_DENIED',
                    'message': '权限不足',
                },
                status=status.HTTP_403_FORBIDDEN
            )
        elif isinstance(exc, Http404):
            response = Response(
                {
                    'error': 'NOT_FOUND',
                    'message': '资源不存在',
                },
                status=status.HTTP_404_NOT_FOUND
            )
        else:
            logger.error(f'Unhandled exception: {exc}', exc_info=True)
            from django.conf import settings
            if settings.DEBUG:
                response = Response(
                    {
                        'error': 'INTERNAL_ERROR',
                        'message': str(exc),
                        'traceback': traceback.format_exc(),
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            else:
                response = Response(
                    {
                        'error': 'INTERNAL_ERROR',
                        'message': '服务器内部错误，请稍后重试',
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
    
    else:
        if isinstance(exc, Http404):
            response.data = {
                'error': 'NOT_FOUND',
                'message': '资源不存在',
            }
        elif response.status_code == status.HTTP_401_UNAUTHORIZED:
            response.data = {
                'error': 'AUTHENTICATION_ERROR',
                'message': '认证失败，请重新登录',
            }
        elif response.status_code == status.HTTP_403_FORBIDDEN:
            response.data = {
                'error': 'PERMISSION_DENIED',
                'message': '权限不足',
            }
        elif response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            response.data = {
                'error': 'RATE_LIMIT_EXCEEDED',
                'message': '请求频率过高，请稍后再试',
            }
    
    return response
