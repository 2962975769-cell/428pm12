import json
from datetime import datetime, timedelta
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from django.conf import settings
from django.core.cache import cache


class RiskControlMiddleware(MiddlewareMixin):
    def process_request(self, request):
        ip = self.get_client_ip(request)
        user_id = request.user.id if request.user.is_authenticated else None
        
        if self.is_ip_blocked(ip):
            return JsonResponse({
                'error': '访问受限，请稍后再试',
                'code': 'IP_BLOCKED'
            }, status=403)
        
        if user_id:
            if self.check_order_frequency(user_id):
                return JsonResponse({
                    'error': '下单频率过高，请稍后再试',
                    'code': 'ORDER_FREQUENCY_EXCEEDED'
                }, status=429)
            
            if self.check_failed_payments(user_id):
                return JsonResponse({
                    'error': '支付失败次数过多，请联系客服',
                    'code': 'TOO_MANY_FAILED_PAYMENTS'
                }, status=403)
        
        return None

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip

    def is_ip_blocked(self, ip):
        cache_key = f'blocked_ip:{ip}'
        return cache.get(cache_key) is not None

    def block_ip(self, ip, hours=24):
        cache_key = f'blocked_ip:{ip}'
        cache.set(cache_key, True, timeout=hours * 3600)

    def check_order_frequency(self, user_id):
        cache_key = f'user_orders:{user_id}:{datetime.now().hour}'
        order_count = cache.get(cache_key, 0)
        
        max_orders = settings.RISK_CONTROL.get('MAX_ORDERS_PER_HOUR', 10)
        return order_count >= max_orders

    def check_failed_payments(self, user_id):
        cache_key = f'failed_payments:{user_id}'
        failed_count = cache.get(cache_key, 0)
        
        max_failures = settings.RISK_CONTROL.get('MAX_FAILED_PAYMENTS', 3)
        return failed_count >= max_failures

    def record_failed_payment(self, user_id):
        cache_key = f'failed_payments:{user_id}'
        failed_count = cache.get(cache_key, 0)
        cache.set(cache_key, failed_count + 1, timeout=3600)
