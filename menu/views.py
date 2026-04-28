from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q, Avg, Count, Sum
from decimal import Decimal

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend

from .models import (
    MenuCategory, Dish, DishOptionGroup, DishOption, DishCombo,
    DishComboItem, InventoryAlert, DishRecommendation, UserDishHistory
)
from .serializers import (
    MenuCategorySerializer, DishSerializer, DishDetailSerializer,
    DishOptionGroupSerializer, DishOptionSerializer, DishComboSerializer,
    DishComboItemSerializer, InventoryAlertSerializer, DishRecommendationSerializer,
    UserDishHistorySerializer
)
from restaurant.models import Restaurant
from user.models import UserPreference, UserDishHistory as UserHistory


class MenuCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = MenuCategorySerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['restaurant', 'is_active']
    search_fields = ['name', 'description']
    ordering_fields = ['sort_order', 'created_at']
    ordering = ['sort_order', '-created_at']

    def get_queryset(self):
        return MenuCategory.objects.all()


class DishViewSet(viewsets.ModelViewSet):
    serializer_class = DishSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['restaurant', 'category', 'status', 'is_featured', 'is_new']
    search_fields = ['name', 'description', 'tags']
    ordering_fields = ['sort_order', 'price', 'sales_count', 'rating', 'created_at']
    ordering = ['-is_featured', 'sort_order', '-sales_count']

    def get_queryset(self):
        return Dish.objects.filter(status=Dish.Status.AVAILABLE)

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return DishDetailSerializer
        return DishSerializer


class DishOptionGroupViewSet(viewsets.ModelViewSet):
    serializer_class = DishOptionGroupSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return DishOptionGroup.objects.filter(is_active=True)


class DishOptionViewSet(viewsets.ModelViewSet):
    serializer_class = DishOptionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return DishOption.objects.filter(is_active=True)


class DishComboViewSet(viewsets.ModelViewSet):
    serializer_class = DishComboSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        return DishCombo.objects.filter(is_active=True)


class InventoryAlertViewSet(viewsets.ModelViewSet):
    serializer_class = InventoryAlertSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.user_type == 'merchant':
            return InventoryAlert.objects.filter(restaurant__owner=user)
        elif user.user_type == 'admin':
            return InventoryAlert.objects.all()
        return InventoryAlert.objects.none()

    @action(detail=True, methods=['post'])
    def acknowledge(self, request, pk=None):
        alert = self.get_object()
        alert.status = InventoryAlert.Status.ACKNOWLEDGED
        alert.acknowledged_by = request.user
        alert.acknowledged_at = timezone.now()
        alert.save()
        return Response(InventoryAlertSerializer(alert).data)

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.status = InventoryAlert.Status.RESOLVED
        alert.resolved_at = timezone.now()
        alert.save()
        return Response(InventoryAlertSerializer(alert).data)


class DishRecommendationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DishRecommendationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return DishRecommendation.objects.filter(user=self.request.user)


class UserDishHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserDishHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserDishHistory.objects.filter(user=self.request.user)


class PersonalizedRecommendationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        limit = int(request.query_params.get('limit', 10))
        restaurant_id = request.query_params.get('restaurant_id')
        
        preferences = UserPreference.objects.filter(user=user, is_active=True)
        
        history = UserHistory.objects.filter(user=user).order_by('-order_count', '-last_ordered_at')[:20]
        
        recommendations = []
        
        if restaurant_id:
            try:
                restaurant = Restaurant.objects.get(id=restaurant_id)
                dishes = Dish.objects.filter(
                    restaurant=restaurant,
                    status=Dish.Status.AVAILABLE
                )
            except Restaurant.DoesNotExist:
                dishes = Dish.objects.none()
        else:
            dishes = Dish.objects.filter(
                status=Dish.Status.AVAILABLE,
                restaurant__is_active=True
            )
        
        for dish in dishes:
            score = 0.0
            
            for pref in preferences:
                if pref.type == UserPreference.PreferenceType.CUISINE:
                    if pref.value in dish.tags or pref.value in dish.description:
                        score += 1.0 * float(pref.weight)
                elif pref.type == UserPreference.PreferenceType.TASTE:
                    if dish.is_spicy and pref.value == 'spicy':
                        score += 1.0 * float(pref.weight)
                    elif not dish.is_spicy and pref.value == 'mild':
                        score += 1.0 * float(pref.weight)
                elif pref.type == UserPreference.PreferenceType.PRICE:
                    try:
                        price_range = pref.value.split('-')
                        if len(price_range) == 2:
                            min_price, max_price = float(price_range[0]), float(price_range[1])
                            if min_price <= dish.current_price <= max_price:
                                score += 0.5 * float(pref.weight)
                    except:
                        pass
            
            for hist in history:
                if hist.dish_id == dish.id:
                    score += 2.0
                    if hist.is_favorite:
                        score += 1.0
                    if hist.rating == 5:
                        score += 0.5
            
            score += dish.sales_count * 0.001
            score += float(dish.rating) * 0.2
            
            if dish.is_featured:
                score += 1.0
            if dish.is_new:
                score += 0.5
            
            if score > 0:
                recommendations.append({
                    'dish': DishSerializer(dish).data,
                    'score': round(score, 2),
                    'reason': self._generate_reason(dish, preferences, history)
                })
        
        recommendations.sort(key=lambda x: x['score'], reverse=True)
        
        return Response({
            'recommendations': recommendations[:limit],
            'total': len(recommendations)
        })

    def _generate_reason(self, dish, preferences, history):
        reasons = []
        
        if dish.is_featured:
            reasons.append('商家推荐')
        if dish.is_new:
            reasons.append('新品上市')
        if dish.sales_count > 100:
            reasons.append('热销商品')
        
        for hist in history:
            if hist.dish_id == dish.id:
                if hist.is_favorite:
                    reasons.append('您的收藏')
                reasons.append('您常点')
                break
        
        for pref in preferences:
            if pref.value in dish.tags:
                reasons.append(f'符合您的{pref.get_type_display()}偏好')
                break
        
        return '，'.join(reasons[:3]) if reasons else '为您推荐'


class PopularRecommendationView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        limit = int(request.query_params.get('limit', 10))
        restaurant_id = request.query_params.get('restaurant_id')
        
        if restaurant_id:
            dishes = Dish.objects.filter(
                restaurant_id=restaurant_id,
                status=Dish.Status.AVAILABLE
            )
        else:
            dishes = Dish.objects.filter(
                status=Dish.Status.AVAILABLE,
                restaurant__is_active=True
            )
        
        dishes = dishes.order_by('-sales_count', '-rating')[:limit]
        
        return Response(DishSerializer(dishes, many=True).data)


class NewRecommendationView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        limit = int(request.query_params.get('limit', 10))
        restaurant_id = request.query_params.get('restaurant_id')
        
        if restaurant_id:
            dishes = Dish.objects.filter(
                restaurant_id=restaurant_id,
                status=Dish.Status.AVAILABLE,
                is_new=True
            )
        else:
            dishes = Dish.objects.filter(
                status=Dish.Status.AVAILABLE,
                restaurant__is_active=True,
                is_new=True
            )
        
        dishes = dishes.order_by('-created_at')[:limit]
        
        return Response(DishSerializer(dishes, many=True).data)


class DishSearchView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        keyword = request.query_params.get('keyword', '')
        restaurant_id = request.query_params.get('restaurant_id')
        category_id = request.query_params.get('category_id')
        min_price = request.query_params.get('min_price')
        max_price = request.query_params.get('max_price')
        is_spicy = request.query_params.get('is_spicy')
        is_featured = request.query_params.get('is_featured')
        
        dishes = Dish.objects.filter(
            status=Dish.Status.AVAILABLE,
            restaurant__is_active=True
        )
        
        if keyword:
            dishes = dishes.filter(
                Q(name__icontains=keyword) |
                Q(description__icontains=keyword) |
                Q(tags__icontains=keyword) |
                Q(ingredients__icontains=keyword)
            )
        
        if restaurant_id:
            dishes = dishes.filter(restaurant_id=restaurant_id)
        
        if category_id:
            dishes = dishes.filter(category_id=category_id)
        
        if min_price:
            dishes = dishes.filter(price__gte=Decimal(min_price))
        
        if max_price:
            dishes = dishes.filter(price__lte=Decimal(max_price))
        
        if is_spicy is not None:
            dishes = dishes.filter(is_spicy=is_spicy.lower() == 'true')
        
        if is_featured is not None:
            dishes = dishes.filter(is_featured=is_featured.lower() == 'true')
        
        sort_by = request.query_params.get('sort_by', 'default')
        if sort_by == 'sales':
            dishes = dishes.order_by('-sales_count')
        elif sort_by == 'price_asc':
            dishes = dishes.order_by('price')
        elif sort_by == 'price_desc':
            dishes = dishes.order_by('-price')
        elif sort_by == 'rating':
            dishes = dishes.order_by('-rating')
        else:
            dishes = dishes.order_by('-is_featured', '-sales_count', '-rating')
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        
        total = dishes.count()
        dishes = dishes[start:end]
        
        return Response({
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': DishSerializer(dishes, many=True).data
        })


class DishDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk=None):
        dish = get_object_or_404(Dish, pk=pk)
        
        if request.user.is_authenticated:
            from analytics.models import UserBehaviorLog
            UserBehaviorLog.objects.create(
                user=request.user,
                behavior_type=UserBehaviorLog.BehaviorType.VIEW_DISH,
                dish=dish,
                restaurant=dish.restaurant,
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
        
        recommendations = Dish.objects.filter(
            restaurant=dish.restaurant,
            status=Dish.Status.AVAILABLE,
            category=dish.category
        ).exclude(pk=dish.pk).order_by('-sales_count')[:5]
        
        data = DishDetailSerializer(dish).data
        data['recommendations'] = DishSerializer(recommendations, many=True).data
        
        return Response(data)


class FavoriteDishesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        histories = UserDishHistory.objects.filter(
            user=request.user,
            is_favorite=True
        ).order_by('-last_ordered_at')
        
        dishes = [h.dish for h in histories if h.dish]
        
        return Response(DishSerializer(dishes, many=True).data)


class ToggleFavoriteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, dish_id=None):
        dish = get_object_or_404(Dish, pk=dish_id)
        
        history, created = UserDishHistory.objects.get_or_create(
            user=request.user,
            dish=dish,
            defaults={'restaurant': dish.restaurant}
        )
        
        history.is_favorite = not history.is_favorite
        history.save()
        
        return Response({
            'is_favorite': history.is_favorite,
            'message': '已收藏' if history.is_favorite else '已取消收藏'
        })


class LowStockDishesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        
        if user.user_type == 'merchant':
            dishes = Dish.objects.filter(
                restaurant__owner=user,
                stock__lte=5,
                status=Dish.Status.AVAILABLE
            ).order_by('stock')
        elif user.user_type == 'admin':
            dishes = Dish.objects.filter(
                stock__lte=5,
                status=Dish.Status.AVAILABLE
            ).order_by('stock')
        else:
            return Response({'error': '无权限查看'}, status=status.HTTP_403_FORBIDDEN)
        
        return Response(DishSerializer(dishes, many=True).data)
