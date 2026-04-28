import re
import logging
from django.conf import settings


class SensitiveDataFilter(logging.Filter):
    
    SENSITIVE_KEYS = {
        'password', 'pwd', 'secret', 'token', 'access_token', 'refresh_token',
        'jwt', 'session', 'cookie', 'api_key', 'apikey', 'credit_card',
        'card_number', 'cvv', 'pin', 'ssn', 'private_key', 'privatekey',
        'sign', 'signature', 'nonce', 'timestamp', 'authorization',
        'db_password', 'redis_password', 'wechat_secret', 'alipay_key',
        'sms_secret', 'oss_secret', 'access_key_secret', 'app_secret'
    }
    
    SENSITIVE_PATTERNS = [
        re.compile(r'Bearer\s+[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE),
        re.compile(r'[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}'),
        re.compile(r'password\s*[=:]\s*[^\s&,"\']+', re.IGNORECASE),
        re.compile(r'(?:\d{4}[-\s]?){3}\d{4}'),
    ]
    
    MASK_REPLACEMENT = '***'
    
    def filter(self, record):
        if not settings.LOG_SENSITIVE_DATA:
            if isinstance(record.msg, str):
                record.msg = self._mask_sensitive_data(record.msg)
            
            if hasattr(record, 'args') and record.args:
                record.args = self._mask_args(record.args)
            
            if hasattr(record, 'exc_text') and record.exc_text:
                record.exc_text = self._mask_sensitive_data(record.exc_text)
        
        return True
    
    def _mask_sensitive_data(self, text: str) -> str:
        if not isinstance(text, str):
            return text
        
        result = text
        
        for pattern in self.SENSITIVE_PATTERNS:
            result = pattern.sub(self.MASK_REPLACEMENT, result)
        
        words = result.split()
        for i, word in enumerate(words):
            for key in self.SENSITIVE_KEYS:
                if key.lower() in word.lower():
                    words[i] = self._mask_word(word)
                    break
        
        return ' '.join(words)
    
    def _mask_word(self, word: str) -> str:
        separators = ['=', ':', '->']
        for sep in separators:
            if sep in word:
                parts = word.rsplit(sep, 1)
                if len(parts) == 2:
                    return f"{parts[0]}{sep}{self.MASK_REPLACEMENT}"
        
        return self.MASK_REPLACEMENT
    
    def _mask_args(self, args):
        if isinstance(args, dict):
            return self._mask_dict(args)
        elif isinstance(args, (list, tuple)):
            return type(args)(self._mask_arg(arg) for arg in args)
        else:
            return self._mask_arg(args)
    
    def _mask_dict(self, data: dict) -> dict:
        result = {}
        for key, value in data.items():
            if isinstance(key, str):
                key_lower = key.lower()
                is_sensitive = any(s.lower() in key_lower for s in self.SENSITIVE_KEYS)
            else:
                is_sensitive = False
            
            if is_sensitive:
                result[key] = self.MASK_REPLACEMENT
            else:
                result[key] = self._mask_arg(value)
        return result
    
    def _mask_arg(self, arg):
        if isinstance(arg, str):
            return self._mask_sensitive_data(arg)
        elif isinstance(arg, dict):
            return self._mask_dict(arg)
        elif isinstance(arg, (list, tuple)):
            return type(arg)(self._mask_arg(item) for item in arg)
        else:
            return arg


def mask_sensitive_data(data):
    filter_instance = SensitiveDataFilter()
    return filter_instance._mask_arg(data)
