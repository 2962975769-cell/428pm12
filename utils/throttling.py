from rest_framework.throttling import SimpleRateThrottle, AnonRateThrottle, UserRateThrottle
from django.core.cache import caches
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


def get_rate_limit_cache():
    try:
        return caches['rate_limit']
    except KeyError:
        return caches['default']


class LoginRateThrottle(SimpleRateThrottle):
    scope = 'login'
    cache = get_rate_limit_cache()
    
    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }


class RegisterRateThrottle(SimpleRateThrottle):
    scope = 'register'
    cache = get_rate_limit_cache()
    
    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }


class SmsRateThrottle(SimpleRateThrottle):
    scope = 'sms'
    cache = get_rate_limit_cache()
    
    def get_cache_key(self, request, view):
        phone = request.data.get('phone')
        if phone:
            ident = f'phone:{phone}'
        else:
            ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }


class PaymentRateThrottle(UserRateThrottle):
    scope = 'payment'
    cache = get_rate_limit_cache()
    
    def allow_request(self, request, view):
        if not request.user or request.user.is_authenticated:
            return super().allow_request(request, view)
        else:
            throttle = AnonRateThrottle()
            throttle.scope = 'payment'
            return throttle.allow_request(request, view)


class OrderRateThrottle(UserRateThrottle):
    scope = 'order'
    cache = get_rate_limit_cache()


class BurstRateThrottle(UserRateThrottle):
    scope = 'burst'
    cache = get_rate_limit_cache()


class SustainedRateThrottle(UserRateThrottle):
    scope = 'sustained'
    cache = get_rate_limit_cache()


class IPRateThrottle(AnonRateThrottle):
    scope = 'ip'
    cache = get_rate_limit_cache()
    
    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }


class PerUserRateThrottle(UserRateThrottle):
    scope = 'user'
    cache = get_rate_limit_cache()
    
    def allow_request(self, request, view):
        if not request.user or not request.user.is_authenticated:
            ip_throttle = IPRateThrottle()
            return ip_throttle.allow_request(request, view)
        
        return super().allow_request(request, view)


class DynamicRateThrottle(SimpleRateThrottle):
    cache = get_rate_limit_cache()
    
    def __init__(self, rate=None, scope=None):
        if rate:
            self.rate = rate
        if scope:
            self.scope = scope
        super().__init__()
    
    def get_cache_key(self, request, view):
        ident = request.user.id if request.user.is_authenticated else self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident
        }


def get_throttle_for_endpoint(endpoint_type: str):
    throttle_configs = {
        'login': LoginRateThrottle,
        'register': RegisterRateThrottle,
        'sms': SmsRateThrottle,
        'payment': PaymentRateThrottle,
        'order': OrderRateThrottle,
        'sensitive': [BurstRateThrottle, SustainedRateThrottle],
    }
    return throttle_configs.get(endpoint_type, [PerUserRateThrottle])


class RateLimiter:
    def __init__(self, key_prefix: str = 'rl', default_rate: str = '100/minute'):
        self.key_prefix = key_prefix
        self.default_rate = default_rate
        self.cache = get_rate_limit_cache()
    
    def check_rate_limit(self, key: str, rate: str = None) -> tuple:
        rate = rate or self.default_rate
        max_requests, duration = self.parse_rate(rate)
        
        cache_key = f'{self.key_prefix}:{key}'
        
        requests = self.cache.get(cache_key, 0)
        if requests >= max_requests:
            return False, max_requests - requests, max_requests
        
        if requests == 0:
            self.cache.set(cache_key, 1, duration)
        else:
            self.cache.set(cache_key, requests + 1)
        
        return True, max_requests - (requests + 1), max_requests
    
    def get_remaining(self, key: str) -> int:
        cache_key = f'{self.key_prefix}:{key}'
        return self.cache.get(cache_key, 0)
    
    def reset(self, key: str):
        cache_key = f'{self.key_prefix}:{key}'
        self.cache.delete(cache_key)
