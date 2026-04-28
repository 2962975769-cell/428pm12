import json
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin


class AccessibilityMiddleware(MiddlewareMixin):
    def process_request(self, request):
        accessibility_mode = request.META.get('HTTP_ACCESSIBILITY_MODE', 'normal')
        request.accessibility_mode = accessibility_mode
        
        if accessibility_mode == 'screen_reader':
            request.accessibility_settings = {
                'screen_reader': True,
                'high_contrast': False,
                'large_font': False,
            }
        elif accessibility_mode == 'high_contrast':
            request.accessibility_settings = {
                'screen_reader': False,
                'high_contrast': True,
                'large_font': False,
            }
        elif accessibility_mode == 'large_font':
            request.accessibility_settings = {
                'screen_reader': False,
                'high_contrast': False,
                'large_font': True,
            }
        else:
            request.accessibility_settings = {
                'screen_reader': False,
                'high_contrast': False,
                'large_font': False,
            }
        
        return None

    def process_response(self, request, response):
        if hasattr(request, 'accessibility_mode'):
            response['Accessibility-Mode'] = request.accessibility_mode
        return response
