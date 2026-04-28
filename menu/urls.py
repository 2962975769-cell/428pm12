from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'categories', views.MenuCategoryViewSet, basename='menu-category')
router.register(r'dishes', views.DishViewSet, basename='dish')
router.register(r'option-groups', views.DishOptionGroupViewSet, basename='dish-option-group')
router.register(r'options', views.DishOptionViewSet, basename='dish-option')
router.register(r'combos', views.DishComboViewSet, basename='dish-combo')
router.register(r'inventory-alerts', views.InventoryAlertViewSet, basename='inventory-alert')
router.register(r'recommendations', views.DishRecommendationViewSet, basename='dish-recommendation')
router.register(r'user-history', views.UserDishHistoryViewSet, basename='user-dish-history')

urlpatterns = [
    path('', include(router.urls)),
    path('recommend/personalized/', views.PersonalizedRecommendationView.as_view(), name='personalized-recommendation'),
    path('recommend/popular/', views.PopularRecommendationView.as_view(), name='popular-recommendation'),
    path('recommend/new/', views.NewRecommendationView.as_view(), name='new-recommendation'),
    path('search/', views.DishSearchView.as_view(), name='dish-search'),
    path('<int:pk>/detail/', views.DishDetailView.as_view(), name='dish-detail'),
    path('favorites/', views.FavoriteDishesView.as_view(), name='favorite-dishes'),
    path('favorites/<int:dish_id>/', views.ToggleFavoriteView.as_view(), name='toggle-favorite'),
    path('low-stock/', views.LowStockDishesView.as_view(), name='low-stock-dishes'),
]
