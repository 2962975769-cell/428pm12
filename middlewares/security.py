from django.utils.deprecation import MiddlewareMixin
from django.http import JsonResponse
import re
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(MiddlewareMixin):
    
    SECURITY_HEADERS = {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-XSS-Protection': '1; mode=block',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'X-Download-Options': 'noopen',
        'X-Permitted-Cross-Domain-Policies': 'none',
        'Permissions-Policy': 'geolocation=(), microphone=(), camera=(), interest-cohort=()',
    }
    
    def process_response(self, request, response):
        for header, value in self.SECURITY_HEADERS.items():
            response[header] = value
        
        if hasattr(request, 'user') and request.user.is_authenticated:
            response['Cache-Control'] = 'no-store, no-cache, must-revalidate, private'
            response['Pragma'] = 'no-cache'
        else:
            response['Cache-Control'] = 'public, max-age=300'
        
        return response


class InputValidationMiddleware(MiddlewareMixin):
    
    DANGEROUS_PATTERNS = [
        re.compile(r'<script[^>]*>.*?</script>', re.IGNORECASE | re.DOTALL),
        re.compile(r'javascript:', re.IGNORECASE),
        re.compile(r'on\w+\s*=', re.IGNORECASE),
        re.compile(r'data:\s*text/html', re.IGNORECASE),
        re.compile(r'vbscript:', re.IGNORECASE),
    ]
    
    SQL_INJECTION_PATTERNS = [
        re.compile(r"'.*--", re.IGNORECASE),
        re.compile(r"'.*;", re.IGNORECASE),
        re.compile(r"\b(AND|OR)\s+\d+=\d+", re.IGNORECASE),
        re.compile(r"\bUNION\s+(ALL\s+)?SELECT", re.IGNORECASE),
        re.compile(r"\bINSERT\s+INTO", re.IGNORECASE),
        re.compile(r"\bDELETE\s+FROM", re.IGNORECASE),
        re.compile(r"\bDROP\s+(TABLE|DATABASE)", re.IGNORECASE),
        re.compile(r"\bUPDATE\s+\w+\s+SET", re.IGNORECASE),
        re.compile(r"\bEXEC(UTE)?\s+", re.IGNORECASE),
        re.compile(r"\bSP_EXECUTESQL\b", re.IGNORECASE),
    ]
    
    def process_request(self, request):
        if request.method in ('POST', 'PUT', 'PATCH'):
            if request.content_type == 'application/json':
                import json
                try:
                    body = request.body.decode('utf-8')
                    data = json.loads(body)
                    
                    if self._contains_dangerous_content(data):
                        logger.warning(
                            f'Suspicious input detected from IP {self._get_client_ip(request)}'
                        )
                        return JsonResponse(
                            {'error': '无效的请求数据'},
                            status=400
                        )
                    
                    if self._contains_sql_injection_patterns(data):
                        logger.warning(
                            f'SQL injection attempt detected from IP {self._get_client_ip(request)}'
                        )
                        return JsonResponse(
                            {'error': '无效的请求数据'},
                            status=400
                        )
                        
                except (json.JSONDecodeError, UnicodeDecodeError):
                    pass
            else:
                for key, value in request.POST.items():
                    if self._is_dangerous_string(value):
                        logger.warning(
                            f'Suspicious input in field {key} from IP {self._get_client_ip(request)}'
                        )
                        return JsonResponse(
                            {'error': f'无效的数据在字段: {key}'},
                            status=400
                        )
        
        return None
    
    def _contains_dangerous_content(self, data):
        if isinstance(data, str):
            return self._is_dangerous_string(data)
        elif isinstance(data, dict):
            for key, value in data.items():
                if self._contains_dangerous_content(key) or self._contains_dangerous_content(value):
                    return True
        elif isinstance(data, list):
            for item in data:
                if self._contains_dangerous_content(item):
                    return True
        return False
    
    def _is_dangerous_string(self, value):
        if not isinstance(value, str):
            return False
        for pattern in self.DANGEROUS_PATTERNS:
            if pattern.search(value):
                return True
        return False
    
    def _contains_sql_injection_patterns(self, data):
        if isinstance(data, str):
            for pattern in self.SQL_INJECTION_PATTERNS:
                if pattern.search(data):
                    return True
        elif isinstance(data, dict):
            for value in data.values():
                if self._contains_sql_injection_patterns(value):
                    return True
        elif isinstance(data, list):
            for item in data:
                if self._contains_sql_injection_patterns(item):
                    return True
        return False
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '')


class RateLimitMiddleware(MiddlewareMixin):
    
    def __init__(self, get_response):
        super().__init__(get_response)
        self._cache = None
    
    @property
    def cache(self):
        if self._cache is None:
            from django.core.cache import caches
            try:
                self._cache = caches['rate_limit']
            except KeyError:
                self._cache = caches['default']
        return self._cache
    
    def process_request(self, request):
        ip = self._get_client_ip(request)
        path = request.path_info
        
        limit = self._get_limit_for_path(path, request.user.is_authenticated if hasattr(request, 'user') else False)
        
        if limit:
            key = f'rl:{ip}:{path}'
            current = self.cache.get(key, 0)
            
            if current >= limit['max']:
                logger.warning(f'Rate limit exceeded for IP {ip} on path {path}')
                return JsonResponse(
                    {
                        'error': '请求频率过高，请稍后再试',
                        'retry_after': limit['window']
                    },
                    status=429
                )
            
            self.cache.set(key, current + 1, limit['window'])
        
        return None
    
    def _get_limit_for_path(self, path, is_authenticated):
        limit_configs = {
            '/api/auth/login': {'max': 5, 'window': 60},
            '/api/auth/register': {'max': 10, 'window': 60},
            '/api/auth/sms': {'max': 3, 'window': 60},
            '/api/payment/': {'max': 10, 'window': 60},
            '/api/order/create': {'max': 20, 'window': 60},
        }
        
        for path_prefix, limit in limit_configs.items():
            if path.startswith(path_prefix):
                return limit
        
        return {
            'max': 100 if is_authenticated else 20,
            'window': 60
        }
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR', '')
