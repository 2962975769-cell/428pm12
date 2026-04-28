from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
import logging
import platform
import sys
from datetime import timedelta

from services.gray_release import gray_service, canary_service

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request):
        health_status = {
            'status': 'healthy',
            'timestamp': timezone.now().isoformat(),
            'version': self._get_version(),
            'components': {}
        }
        
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            health_status['components']['database'] = {'status': 'healthy'}
        except Exception as e:
            health_status['components']['database'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['status'] = 'unhealthy'
        
        try:
            cache.set('health_check_ping', 'pong', 10)
            result = cache.get('health_check_ping')
            if result == 'pong':
                health_status['components']['cache'] = {'status': 'healthy'}
            else:
                health_status['components']['cache'] = {
                    'status': 'degraded',
                    'message': 'Cache read/write test failed'
                }
        except Exception as e:
            health_status['components']['cache'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['status'] = 'unhealthy'
        
        health_status['components']['system'] = {
            'status': 'healthy',
            'platform': platform.system(),
            'python_version': sys.version,
            'python_path': sys.executable
        }
        
        status_code = status.HTTP_200_OK if health_status['status'] == 'healthy' else status.HTTP_503_SERVICE_UNAVAILABLE
        
        return Response(health_status, status=status_code)
    
    def _get_version(self):
        try:
            from importlib.metadata import version
            return version('ordering-system')
        except Exception:
            return '1.0.0'


class ReadinessCheckView(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request):
        from celery import current_app as celery_app
        
        readiness = {
            'status': 'ready',
            'timestamp': timezone.now().isoformat(),
            'checks': {}
        }
        
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            readiness['checks']['database'] = 'ready'
        except Exception as e:
            readiness['checks']['database'] = 'not_ready'
            readiness['status'] = 'not_ready'
            logger.error(f'Database readiness check failed: {e}')
        
        try:
            cache.ping()
            readiness['checks']['cache'] = 'ready'
        except Exception as e:
            readiness['checks']['cache'] = 'not_ready'
            readiness['status'] = 'not_ready'
            logger.error(f'Cache readiness check failed: {e}')
        
        try:
            celery_inspect = celery_app.control.inspect()
            celery_stats = celery_inspect.stats()
            if celery_stats:
                readiness['checks']['celery'] = 'ready'
                readiness['celery_workers'] = list(celery_stats.keys())
            else:
                readiness['checks']['celery'] = 'not_ready'
                readiness['status'] = 'not_ready'
        except Exception as e:
            readiness['checks']['celery'] = 'not_ready'
            readiness['status'] = 'not_ready'
            logger.error(f'Celery readiness check failed: {e}')
        
        status_code = status.HTTP_200_OK if readiness['status'] == 'ready' else status.HTTP_503_SERVICE_UNAVAILABLE
        
        return Response(readiness, status=status_code)


class LivenessCheckView(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request):
        return Response({
            'status': 'alive',
            'timestamp': timezone.now().isoformat()
        }, status=status.HTTP_200_OK)


class MetricsView(APIView):
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        import gc
        import os
        import psutil
        
        process = psutil.Process(os.getpid())
        mem_info = process.memory_info()
        
        metrics = {
            'timestamp': timezone.now().isoformat(),
            'system': {
                'cpu_percent': psutil.cpu_percent(interval=0.1),
                'memory': {
                    'rss_mb': mem_info.rss / (1024 * 1024),
                    'vms_mb': mem_info.vms / (1024 * 1024),
                    'percent': process.memory_percent()
                }
            },
            'python': {
                'gc_objects': len(gc.get_objects()),
                'gc_generations': [
                    {'generation': 0, 'count': gc.get_count()[0]},
                    {'generation': 1, 'count': gc.get_count()[1]},
                    {'generation': 2, 'count': gc.get_count()[2]}
                ]
            },
            'database': self._get_db_metrics(),
            'cache': self._get_cache_stats()
        }
        
        return Response(metrics)
    
    def _get_db_metrics(self):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        count(*) as connections,
                        now() as current_time
                    FROM pg_stat_activity
                    WHERE datname = current_database()
                """)
                row = cursor.fetchone()
                
                return {
                    'connections': row[0],
                    'status': 'healthy'
                }
        except Exception as e:
            return {
                'status': 'unavailable',
                'error': str(e)
            }
    
    def _get_cache_stats(self):
        try:
            stats = cache._cache.get_stats() if hasattr(cache._cache, 'get_stats') else None
            return {
                'status': 'healthy',
                'stats': stats
            }
        except Exception as e:
            return {
                'status': 'unavailable',
                'error': str(e)
            }


class GrayReleaseConfigView(APIView):
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        stats = gray_service.get_gray_stats()
        return Response(stats)
    
    def post(self, request):
        enabled = request.data.get('enabled')
        percentage = request.data.get('percentage')
        version = request.data.get('version')
        
        if enabled is not None:
            gray_service.set_enabled(enabled)
        
        if percentage is not None:
            try:
                percentage = int(percentage)
                gray_service.set_gray_percentage(percentage)
            except ValueError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
        if version:
            gray_service.set_current_version(version)
        
        return Response(gray_service.get_gray_stats())


class GrayUserManagementView(APIView):
    permission_classes = [IsAdminUser]
    
    def post(self, request, user_id=None):
        action = request.data.get('action')
        
        if action == 'add':
            user_ids = request.data.get('user_ids', [])
            if user_id:
                user_ids.append(user_id)
            
            for uid in user_ids:
                gray_service.add_gray_user(int(uid))
            
            return Response({
                'message': f'Added {len(user_ids)} users to gray group'
            })
        
        elif action == 'remove':
            user_ids = request.data.get('user_ids', [])
            if user_id:
                user_ids.append(user_id)
            
            for uid in user_ids:
                gray_service.remove_gray_user(int(uid))
            
            return Response({
                'message': f'Removed {len(user_ids)} users from gray group'
            })
        
        return Response({'error': 'Invalid action'}, status=status.HTTP_400_BAD_REQUEST)
    
    def get(self, request, user_id=None):
        if user_id:
            is_gray = gray_service.is_gray_user(int(user_id))
            return Response({
                'user_id': user_id,
                'is_gray_user': is_gray
            })
        
        return Response({'error': 'user_id required'}, status=status.HTTP_400_BAD_REQUEST)


class CanaryMetricsView(APIView):
    permission_classes = [IsAdminUser]
    
    def get(self, request):
        baseline_version = request.query_params.get('baseline', 'stable')
        canary_version = request.query_params.get('canary', 'canary')
        
        comparison = canary_service.compare_versions(baseline_version, canary_version)
        
        return Response({
            'baseline_version': baseline_version,
            'canary_version': canary_version,
            'comparison': comparison
        })
    
    def post(self, request):
        version = request.data.get('version')
        metric = request.data.get('metric')
        value = request.data.get('value')
        
        if not all([version, metric, value is not None]):
            return Response(
                {'error': 'version, metric, and value are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            value = float(value)
        except (TypeError, ValueError):
            return Response(
                {'error': 'value must be a number'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        canary_service.record_canary_metric(version, metric, value)
        
        return Response({'status': 'recorded'})
