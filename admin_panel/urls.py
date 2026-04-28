from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'admins', views.AdminUserViewSet, basename='admin-user')
router.register(r'roles', views.RolePermissionViewSet, basename='role-permission')
router.register(r'operation-logs', views.OperationLogViewSet, basename='operation-log')
router.register(r'risk-rules', views.RiskControlRuleViewSet, basename='risk-control-rule')
router.register(r'risk-events', views.RiskEventViewSet, basename='risk-event')
router.register(r'system-configs', views.SystemConfigViewSet, basename='system-config')
router.register(r'partners', views.PartnerViewSet, basename='partner')

urlpatterns = [
    path('', include(router.urls)),
    path('login/', views.AdminLoginView.as_view(), name='admin-login'),
    path('logout/', views.AdminLogoutView.as_view(), name='admin-logout'),
    path('dashboard/', views.AdminDashboardView.as_view(), name='admin-dashboard'),
    path('stats/overview/', views.PlatformStatsView.as_view(), name='platform-stats'),
    path('stats/cross-merchant/', views.CrossMerchantInsightView.as_view(), name='cross-merchant-insight'),
    path('users/manage/', views.UserManagementView.as_view(), name='user-management'),
    path('users/<int:pk>/suspend/', views.SuspendUserView.as_view(), name='suspend-user'),
    path('restaurants/audit/', views.RestaurantAuditView.as_view(), name='restaurant-audit'),
    path('restaurants/<int:pk>/approve/', views.ApproveRestaurantView.as_view(), name='approve-restaurant'),
    path('restaurants/<int:pk>/reject/', views.RejectRestaurantView.as_view(), name='reject-restaurant'),
    path('risk-events/<int:pk>/handle/', views.HandleRiskEventView.as_view(), name='handle-risk-event'),
    path('risk-events/batch-handle/', views.BatchHandleRiskEventView.as_view(), name='batch-handle-risk-event'),
    path('permissions/list/', views.PermissionListView.as_view(), name='permission-list'),
    path('configs/batch-update/', views.BatchUpdateConfigView.as_view(), name='batch-update-config'),
    path('partners/<int:pk>/status/', views.UpdatePartnerStatusView.as_view(), name='update-partner-status'),
]
