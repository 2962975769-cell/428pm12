from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'daily-sales', views.DailySalesReportViewSet, basename='daily-sales-report')
router.register(r'dish-sales', views.DishSalesReportViewSet, basename='dish-sales-report')
router.register(r'behavior-logs', views.UserBehaviorLogViewSet, basename='user-behavior-log')
router.register(r'platform-overview', views.PlatformOverviewViewSet, basename='platform-overview')
router.register(r'user-retention', views.UserRetentionViewSet, basename='user-retention')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/', views.DashboardView.as_view(), name='analytics-dashboard'),
    path('restaurant-dashboard/', views.RestaurantDashboardView.as_view(), name='restaurant-dashboard'),
    path('sales-trend/', views.SalesTrendView.as_view(), name='sales-trend'),
    path('order-stats/', views.OrderStatisticsView.as_view(), name='order-stats'),
    path('user-stats/', views.UserStatisticsView.as_view(), name='user-stats'),
    path('dish-stats/', views.DishStatisticsView.as_view(), name='dish-stats'),
    path('revenue-breakdown/', views.RevenueBreakdownView.as_view(), name='revenue-breakdown'),
    path('export/sales/', views.ExportSalesReportView.as_view(), name='export-sales-report'),
    path('export/orders/', views.ExportOrderReportView.as_view(), name='export-order-report'),
]
