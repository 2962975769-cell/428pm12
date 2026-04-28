from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'notifications', views.NotificationViewSet, basename='notification')
router.register(r'user-notifications', views.UserNotificationViewSet, basename='user-notification')
router.register(r'devices', views.DeviceViewSet, basename='device')
router.register(r'push-messages', views.PushMessageViewSet, basename='push-message')
router.register(r'sms-messages', views.SMSMessageViewSet, basename='sms-message')
router.register(r'verification-codes', views.VerificationCodeViewSet, basename='verification-code')

urlpatterns = [
    path('', include(router.urls)),
    path('my-notifications/', views.MyNotificationsView.as_view(), name='my-notifications'),
    path('my-notifications/unread-count/', views.UnreadNotificationCountView.as_view(), name='unread-notification-count'),
    path('my-notifications/<int:pk>/read/', views.MarkAsReadView.as_view(), name='mark-as-read'),
    path('my-notifications/mark-all-read/', views.MarkAllAsReadView.as_view(), name='mark-all-as-read'),
    path('devices/register/', views.RegisterDeviceView.as_view(), name='register-device'),
    path('devices/unregister/', views.UnregisterDeviceView.as_view(), name='unregister-device'),
    path('devices/update-token/', views.UpdatePushTokenView.as_view(), name='update-push-token'),
    path('push/send/', views.SendPushView.as_view(), name='send-push'),
    path('push/batch-send/', views.BatchSendPushView.as_view(), name='batch-send-push'),
    path('sms/send/', views.SendSMSView.as_view(), name='send-sms'),
    path('verification-code/send/', views.SendVerificationCodeView.as_view(), name='send-verification-code'),
    path('verification-code/verify/', views.VerifyCodeView.as_view(), name='verify-code'),
    path('notification/<int:pk>/publish/', views.PublishNotificationView.as_view(), name='publish-notification'),
]
