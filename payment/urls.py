from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'payments', views.PaymentViewSet, basename='payment')
router.register(r'refunds', views.RefundViewSet, basename='refund')
router.register(r'balance-transactions', views.BalanceTransactionViewSet, basename='balance-transaction')
router.register(r'recharge-orders', views.RechargeOrderViewSet, basename='recharge-order')
router.register(r'recharge-packages', views.RechargePackageViewSet, basename='recharge-package')

urlpatterns = [
    path('', include(router.urls)),
    path('create/', views.CreatePaymentView.as_view(), name='create-payment'),
    path('<int:pk>/pay/', views.PayOrderView.as_view(), name='pay-order'),
    path('wechat/callback/', views.WeChatPayCallbackView.as_view(), name='wechat-pay-callback'),
    path('alipay/callback/', views.AliPayCallbackView.as_view(), name='alipay-callback'),
    path('refund/apply/', views.ApplyRefundView.as_view(), name='apply-refund'),
    path('balance/', views.UserBalanceDetailView.as_view(), name='user-balance-detail'),
    path('balance/recharge/', views.RechargeBalanceView.as_view(), name='recharge-balance'),
    path('balance/withdraw/', views.WithdrawBalanceView.as_view(), name='withdraw-balance'),
    path('methods/', views.PaymentMethodsView.as_view(), name='payment-methods'),
    path('<int:pk>/status/', views.PaymentStatusView.as_view(), name='payment-status'),
]
