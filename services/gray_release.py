from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from datetime import timedelta
from typing import Dict, List, Optional, Any
import hashlib
import logging
import json

logger = logging.getLogger(__name__)


class GrayReleaseService:
    GRAY_USER_CACHE_KEY = 'gray:users'
    GRAY_VERSION_CACHE_KEY = 'gray:version'
    GRAY_CONFIG_CACHE_KEY = 'gray:config'
    GRAY_USER_LOCK_KEY = 'gray:user_lock:'
    
    def __init__(self):
        self.enabled = getattr(settings, 'GRAY_RELEASE_ENABLED', False)
        self.default_percentage = getattr(settings, 'GRAY_USER_PERCENTAGE', 10)
        self.default_version = getattr(settings, 'GRAY_VERSION_TAG', 'v1')
    
    def is_enabled(self) -> bool:
        cached_enabled = cache.get(f'{self.GRAY_CONFIG_CACHE_KEY}:enabled')
        if cached_enabled is not None:
            return cached_enabled
        return self.enabled
    
    def set_enabled(self, enabled: bool, ttl: int = 86400):
        cache.set(f'{self.GRAY_CONFIG_CACHE_KEY}:enabled', enabled, ttl)
        logger.info(f'Gray release {"enabled" if enabled else "disabled"}')
    
    def get_config(self) -> Dict[str, Any]:
        config = cache.get(self.GRAY_CONFIG_CACHE_KEY)
        if config:
            return config
        
        return {
            'enabled': self.enabled,
            'percentage': self.default_percentage,
            'version': self.default_version,
            'rules': []
        }
    
    def update_config(self, config: Dict[str, Any], ttl: int = 86400):
        cache.set(self.GRAY_CONFIG_CACHE_KEY, config, ttl)
        logger.info(f'Gray release config updated: {config}')
    
    def get_gray_percentage(self) -> int:
        config = self.get_config()
        return config.get('percentage', self.default_percentage)
    
    def set_gray_percentage(self, percentage: int, ttl: int = 86400):
        if not (0 <= percentage <= 100):
            raise ValueError('Percentage must be between 0 and 100')
        
        config = self.get_config()
        config['percentage'] = percentage
        self.update_config(config, ttl)
        
        logger.info(f'Gray release percentage set to {percentage}%')
    
    def get_current_version(self) -> str:
        config = self.get_config()
        return config.get('version', self.default_version)
    
    def set_current_version(self, version: str, ttl: int = 86400):
        config = self.get_config()
        config['version'] = version
        self.update_config(config, ttl)
        
        logger.info(f'Gray release version set to {version}')
    
    def should_use_gray_version(self, user_id: int = None, 
                                 session_id: str = None,
                                 ip_address: str = None) -> bool:
        if not self.is_enabled():
            return False
        
        if user_id:
            user_gray_status = self.is_gray_user(user_id)
            if user_gray_status is not None:
                return user_gray_status
        
        identifier = self._get_identifier(user_id, session_id, ip_address)
        if not identifier:
            return False
        
        hash_value = self._hash_identifier(identifier)
        percentage = self.get_gray_percentage()
        
        result = hash_value % 100 < percentage
        
        logger.debug(
            f'Gray release check: identifier={identifier[:8]}..., '
            f'hash={hash_value}, percentage={percentage}%, result={result}'
        )
        
        return result
    
    def _get_identifier(self, user_id: int = None, 
                        session_id: str = None,
                        ip_address: str = None) -> Optional[str]:
        if user_id:
            return f'user:{user_id}'
        elif session_id:
            return f'session:{session_id}'
        elif ip_address:
            return f'ip:{ip_address}'
        return None
    
    def _hash_identifier(self, identifier: str) -> int:
        hash_obj = hashlib.sha256(identifier.encode())
        hash_hex = hash_obj.hexdigest()
        return int(hash_hex[:8], 16)
    
    def add_gray_user(self, user_id: int, ttl: int = 86400 * 7):
        cache.set(f'{self.GRAY_USER_CACHE_KEY}:{user_id}', True, ttl)
        logger.info(f'User {user_id} added to gray release group')
    
    def remove_gray_user(self, user_id: int):
        cache.delete(f'{self.GRAY_USER_CACHE_KEY}:{user_id}')
        logger.info(f'User {user_id} removed from gray release group')
    
    def is_gray_user(self, user_id: int) -> Optional[bool]:
        return cache.get(f'{self.GRAY_USER_CACHE_KEY}:{user_id}')
    
    def add_gray_rule(self, rule: Dict[str, Any], ttl: int = 86400):
        config = self.get_config()
        rules = config.get('rules', [])
        rules.append({
            **rule,
            'created_at': timezone.now().isoformat()
        })
        config['rules'] = rules
        self.update_config(config, ttl)
        
        logger.info(f'Gray release rule added: {rule}')
    
    def get_gray_rules(self) -> List[Dict[str, Any]]:
        config = self.get_config()
        return config.get('rules', [])
    
    def clear_gray_rules(self):
        config = self.get_config()
        config['rules'] = []
        self.update_config(config)
        
        logger.info('Gray release rules cleared')
    
    def get_gray_stats(self) -> Dict[str, Any]:
        return {
            'enabled': self.is_enabled(),
            'percentage': self.get_gray_percentage(),
            'version': self.get_current_version(),
            'rules_count': len(self.get_gray_rules()),
            'config': self.get_config()
        }


class CanaryReleaseService:
    CANARY_WEIGHT_KEY = 'canary:weight'
    CANARY_VERSION_KEY = 'canary:version'
    CANARY_METRICS_KEY = 'canary:metrics'
    
    def __init__(self):
        self.enabled = False
        self.default_weight = 10
    
    def set_canary_weight(self, percentage: int, ttl: int = 86400):
        if not (0 <= percentage <= 100):
            raise ValueError('Percentage must be between 0 and 100')
        
        cache.set(self.CANARY_WEIGHT_KEY, percentage, ttl)
        logger.info(f'Canary release weight set to {percentage}%')
    
    def get_canary_weight(self) -> int:
        return cache.get(self.CANARY_WEIGHT_KEY, self.default_weight)
    
    def set_canary_version(self, version: str, ttl: int = 86400):
        cache.set(self.CANARY_VERSION_KEY, version, ttl)
        logger.info(f'Canary release version set to {version}')
    
    def get_canary_version(self) -> Optional[str]:
        return cache.get(self.CANARY_VERSION_KEY)
    
    def record_canary_metric(self, version: str, metric: str, value: float):
        now = timezone.now()
        metrics_key = f'{self.CANARY_METRICS_KEY}:{version}:{metric}'
        
        current = cache.get(metrics_key)
        if current is None:
            current = {
                'values': [],
                'timestamps': [],
                'count': 0,
                'sum': 0.0,
                'min': None,
                'max': None
            }
        
        current['values'].append(value)
        current['timestamps'].append(now.isoformat())
        current['count'] += 1
        current['sum'] += value
        current['min'] = min(current['min'], value) if current['min'] is not None else value
        current['max'] = max(current['max'], value) if current['max'] is not None else value
        
        if len(current['values']) > 1000:
            current['values'] = current['values'][-1000:]
            current['timestamps'] = current['timestamps'][-1000:]
        
        cache.set(metrics_key, current, 3600 * 24)
    
    def get_canary_metrics(self, version: str) -> Dict[str, Any]:
        metrics = {}
        for key in cache.keys(f'{self.CANARY_METRICS_KEY}:{version}:*'):
            metric_name = key.split(':')[-1]
            data = cache.get(key)
            if data:
                metrics[metric_name] = {
                    'count': data['count'],
                    'sum': data['sum'],
                    'min': data['min'],
                    'max': data['max'],
                    'avg': data['sum'] / data['count'] if data['count'] > 0 else 0
                }
        return metrics
    
    def compare_versions(self, baseline_version: str, canary_version: str) -> Dict[str, Any]:
        baseline_metrics = self.get_canary_metrics(baseline_version)
        canary_metrics = self.get_canary_metrics(canary_version)
        
        comparison = {}
        for metric_name in set(baseline_metrics.keys()) | set(canary_metrics.keys()):
            baseline = baseline_metrics.get(metric_name, {})
            canary = canary_metrics.get(metric_name, {})
            
            baseline_avg = baseline.get('avg', 0)
            canary_avg = canary.get('avg', 0)
            
            if baseline_avg > 0:
                change_percent = ((canary_avg - baseline_avg) / baseline_avg) * 100
            else:
                change_percent = 0
            
            comparison[metric_name] = {
                'baseline': baseline_avg,
                'canary': canary_avg,
                'change_percent': change_percent,
                'baseline_count': baseline.get('count', 0),
                'canary_count': canary.get('count', 0)
            }
        
        return comparison


gray_service = GrayReleaseService()
canary_service = CanaryReleaseService()
