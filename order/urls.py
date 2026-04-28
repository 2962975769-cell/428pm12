from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'orders', views.OrderViewSet, basename='order')
router.register(r'order-items', views.OrderItemViewSet, basename='order-item')
router.register(r'status-history', views.OrderStatusHistoryViewSet, basename='order-status-history')
router.register(r'delivery-tracking', views.DeliveryTrackingViewSet, basename='delivery-tracking')
router.register(r'location-history', views.DeliveryLocationHistoryViewSet, basename='delivery-location-history')
router.register(r'group-buys', views.GroupBuyViewSet, basename='group-buy')
router.register(r'group-participants', views.GroupBuyParticipantViewSet, basename='group-participant')
router.register(r'offline-orders', views.OfflineOrderViewSet, basename='offline-order')

urlpatterns = [
    path('', include(router.urls)),
    path('create/', views.CreateOrderView.as_view(), name='create-order'),
    path('preview/', views.OrderPreviewView.as_view(), name='order-preview'),
    path('my-orders/', views.MyOrdersView.as_view(), name='my-orders'),
    path('restaurant-orders/', views.RestaurantOrdersView.as_view(), name='restaurant-orders'),
    path('<int:pk>/cancel/', views.CancelOrderView.as_view(), name='cancel-order'),
    path('<int:pk>/confirm/', views.ConfirmOrderView.as_view(), name='confirm-order'),
    path('<int:pk>/complete/', views.CompleteOrderView.as_view(), name='complete-order'),
    path('<int:pk>/tracking/', views.OrderTrackingView.as_view(), name='order-tracking'),
    path('<int:pk>/status/update/', views.UpdateOrderStatusView.as_view(), name='update-order-status'),
    path('group-buy/create/', views.CreateGroupBuyView.as_view(), name='create-group-buy'),
    path('group-buy/<str:group_no>/join/', views.JoinGroupBuyView.as_view(), name='join-group-buy'),
    path('offline/sync/', views.SyncOfflineOrderView.as_view(), name='sync-offline-order'),
    path('offline/batch-sync/', views.BatchSyncOfflineOrderView.as_view(), name='batch-sync-offline-order'),
]
