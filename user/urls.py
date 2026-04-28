from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'profiles', views.UserProfileViewSet, basename='user-profile')
router.register(r'addresses', views.UserAddressViewSet, basename='user-address')
router.register(r'member-profiles', views.MemberProfileViewSet, basename='member-profile')
router.register(r'point-transactions', views.PointTransactionViewSet, basename='point-transaction')
router.register(r'preferences', views.UserPreferenceViewSet, basename='user-preference')
router.register(r'reviews', views.ReviewViewSet, basename='review')
router.register(r'social-shares', views.SocialShareViewSet, basename='social-share')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/phone-login/', views.PhoneLoginView.as_view(), name='phone-login'),
    path('auth/wechat-login/', views.WeChatLoginView.as_view(), name='wechat-login'),
    path('auth/register/', views.UserRegisterView.as_view(), name='user-register'),
    path('auth/send-code/', views.SendVerificationCodeView.as_view(), name='send-verification-code'),
    path('me/', views.CurrentUserView.as_view(), name='current-user'),
    path('me/update/', views.UpdateUserView.as_view(), name='update-user'),
    path('member-levels/', views.MemberLevelListView.as_view(), name='member-level-list'),
    path('balance/', views.UserBalanceView.as_view(), name='user-balance'),
    path('balance/transactions/', views.BalanceTransactionListView.as_view(), name='balance-transactions'),
    path('recharge/packages/', views.RechargePackageListView.as_view(), name='recharge-packages'),
    path('recharge/', views.RechargeView.as_view(), name='recharge'),
]
