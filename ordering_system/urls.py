"""
URL configuration for ordering_system project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

from utils.health_check import (
    HealthCheckView, ReadinessCheckView, LivenessCheckView,
    MetricsView, GrayReleaseConfigView, GrayUserManagementView, CanaryMetricsView
)

schema_view = get_schema_view(
    openapi.Info(
        title="在线点餐系统API",
        default_version='v1',
        description="在线点餐小程序API文档",
        terms_of_service="https://www.example.com/terms/",
        contact=openapi.Contact(email="contact@example.com"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('knox.urls')),
    path('api/v1/users/', include('user.urls')),
    path('api/v1/restaurants/', include('restaurant.urls')),
    path('api/v1/menus/', include('menu.urls')),
    path('api/v1/orders/', include('order.urls')),
    path('api/v1/payments/', include('payment.urls')),
    path('api/v1/marketing/', include('marketing.urls')),
    path('api/v1/analytics/', include('analytics.urls')),
    path('api/v1/admin/', include('admin_panel.urls')),
    path('api/v1/notifications/', include('notification.urls')),
    
    path('health/', HealthCheckView.as_view(), name='health_check'),
    path('health/ready/', ReadinessCheckView.as_view(), name='readiness_check'),
    path('health/live/', LivenessCheckView.as_view(), name='liveness_check'),
    
    path('metrics/', MetricsView.as_view(), name='metrics'),
    
    path('api/v1/admin/gray/', GrayReleaseConfigView.as_view(), name='gray_config'),
    path('api/v1/admin/gray/users/', GrayUserManagementView.as_view(), name='gray_users'),
    path('api/v1/admin/gray/users/<int:user_id>/', GrayUserManagementView.as_view(), name='gray_user_detail'),
    path('api/v1/admin/canary/metrics/', CanaryMetricsView.as_view(), name='canary_metrics'),
    
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
