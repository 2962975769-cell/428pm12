from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'coupons', views.CouponViewSet, basename='coupon')
router.register(r'user-coupons', views.UserCouponViewSet, basename='user-coupon')
router.register(r'promotions', views.PromotionViewSet, basename='promotion')
router.register(r'flash-sales', views.FlashSaleViewSet, basename='flash-sale')
router.register(r'flash-sale-orders', views.FlashSaleOrderViewSet, basename='flash-sale-order')

urlpatterns = [
    path('', include(router.urls)),
    path('coupons/available/', views.AvailableCouponsView.as_view(), name='available-coupons'),
    path('coupons/<int:pk>/collect/', views.CollectCouponView.as_view(), name='collect-coupon'),
    path('my-coupons/', views.MyCouponsView.as_view(), name='my-coupons'),
    path('my-coupons/usable/', views.UsableCouponsView.as_view(), name='usable-coupons'),
    path('promotions/active/', views.ActivePromotionsView.as_view(), name='active-promotions'),
    path('promotions/<int:pk>/detail/', views.PromotionDetailView.as_view(), name='promotion-detail'),
    path('flash-sales/ongoing/', views.OngoingFlashSalesView.as_view(), name='ongoing-flash-sales'),
    path('flash-sales/<int:pk>/purchase/', views.PurchaseFlashSaleView.as_view(), name='purchase-flash-sale'),
    path('calculate-discount/', views.CalculateDiscountView.as_view(), name='calculate-discount'),
]
