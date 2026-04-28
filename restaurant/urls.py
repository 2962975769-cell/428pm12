from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'restaurants', views.RestaurantViewSet, basename='restaurant')
router.register(r'staffs', views.RestaurantStaffViewSet, basename='restaurant-staff')
router.register(r'business-hours', views.BusinessHoursViewSet, basename='business-hours')
router.register(r'delivery-zones', views.DeliveryZoneViewSet, basename='delivery-zone')
router.register(r'statistics', views.RestaurantStatisticsViewSet, basename='restaurant-statistics')

urlpatterns = [
    path('', include(router.urls)),
    path('nearby/', views.NearbyRestaurantsView.as_view(), name='nearby-restaurants'),
    path('search/', views.RestaurantSearchView.as_view(), name='restaurant-search'),
    path('<int:pk>/menu/', views.RestaurantMenuView.as_view(), name='restaurant-menu'),
    path('<int:pk>/categories/', views.RestaurantCategoriesView.as_view(), name='restaurant-categories'),
    path('<int:pk>/reviews/', views.RestaurantReviewsView.as_view(), name='restaurant-reviews'),
    path('<int:pk>/status/', views.RestaurantStatusView.as_view(), name='restaurant-status'),
    path('my-restaurants/', views.MyRestaurantsView.as_view(), name='my-restaurants'),
]
