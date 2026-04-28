from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
import random
import requests

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    User, UserAddress, MemberLevel, MemberProfile, PointTransaction,
    UserPreference, Review, ReviewLike, SocialShare
)
from .serializers import (
    UserSerializer, UserCreateSerializer, UserAddressSerializer,
    MemberLevelSerializer, MemberProfileSerializer, PointTransactionSerializer,
    UserPreferenceSerializer, ReviewSerializer, ReviewCreateSerializer,
    SocialShareSerializer, PhoneLoginSerializer, WeChatLoginSerializer
)
from notification.models import VerificationCode
from payment.models import UserBalance, RechargePackage, BalanceTransaction
from payment.serializers import UserBalanceSerializer, RechargePackageSerializer, BalanceTransactionSerializer

User = get_user_model()


class UserProfileViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return User.objects.filter(id=self.request.user.id)


class UserAddressViewSet(viewsets.ModelViewSet):
    serializer_class = UserAddressSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserAddress.objects.filter(user=self.request.user, is_active=True)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @action(detail=True, methods=['post'])
    def set_default(self, request, pk=None):
        address = self.get_object()
        UserAddress.objects.filter(user=request.user, is_default=True).update(is_default=False)
        address.is_default = True
        address.save()
        return Response(UserAddressSerializer(address).data)


class MemberProfileViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MemberProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MemberProfile.objects.filter(user=self.request.user)


class PointTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PointTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PointTransaction.objects.filter(user=self.request.user)


class UserPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = UserPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserPreference.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == 'create':
            return ReviewCreateSerializer
        return ReviewSerializer

    @action(detail=True, methods=['post'])
    def like(self, request, pk=None):
        review = self.get_object()
        like, created = ReviewLike.objects.get_or_create(
            review=review,
            user=request.user
        )
        if created:
            review.likes_count += 1
            review.save()
            return Response({'message': '点赞成功'})
        else:
            like.delete()
            review.likes_count = max(0, review.likes_count - 1)
            review.save()
            return Response({'message': '取消点赞'})


class SocialShareViewSet(viewsets.ModelViewSet):
    serializer_class = SocialShareSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SocialShare.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PhoneLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = PhoneLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        phone = serializer.validated_data['phone']
        code = serializer.validated_data.get('code')
        password = serializer.validated_data.get('password')

        if code:
            try:
                verification = VerificationCode.objects.get(
                    phone=phone,
                    code=code,
                    type=VerificationCode.CodeType.LOGIN,
                    is_used=False
                )
                if verification.is_expired:
                    return Response({'error': '验证码已过期'}, status=status.HTTP_400_BAD_REQUEST)
                verification.is_used = True
                verification.used_at = timezone.now()
                verification.save()
            except VerificationCode.DoesNotExist:
                return Response({'error': '验证码无效'}, status=status.HTTP_400_BAD_REQUEST)
            
            user, created = User.objects.get_or_create(phone=phone)
            if created:
                from .models import MemberProfile
                MemberProfile.objects.create(
                    user=user,
                    level=MemberLevel.objects.filter(is_active=True).order_by('level').first()
                )
                from payment.models import UserBalance
                UserBalance.objects.create(user=user)
        
        elif password:
            try:
                user = User.objects.get(phone=phone)
                if not user.check_password(password):
                    return Response({'error': '密码错误'}, status=status.HTTP_400_BAD_REQUEST)
            except User.DoesNotExist:
                return Response({'error': '用户不存在'}, status=status.HTTP_400_BAD_REQUEST)
        
        else:
            return Response({'error': '请提供验证码或密码'}, status=status.HTTP_400_BAD_REQUEST)

        refresh = RefreshToken.for_user(user)
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserSerializer(user).data
        })


class WeChatLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = WeChatLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        code = serializer.validated_data['code']
        app_id = settings.WECHAT_APP_ID
        app_secret = settings.WECHAT_APP_SECRET
        
        url = f'https://api.weixin.qq.com/sns/jscode2session?appid={app_id}&secret={app_secret}&js_code={code}&grant_type=authorization_code'
        response = requests.get(url)
        data = response.json()
        
        if 'errcode' in data:
            return Response({'error': data.get('errmsg', '微信登录失败')}, status=status.HTTP_400_BAD_REQUEST)
        
        openid = data.get('openid')
        session_key = data.get('session_key')
        unionid = data.get('unionid')
        
        user, created = User.objects.get_or_create(
            openid=openid,
            defaults={
                'phone': f'wx_{openid[:11]}',
                'unionid': unionid
            }
        )
        
        if created:
            from .models import MemberProfile
            MemberProfile.objects.create(
                user=user,
                level=MemberLevel.objects.filter(is_active=True).order_by('level').first()
            )
            from payment.models import UserBalance
            UserBalance.objects.create(user=user)
        
        refresh = RefreshToken.for_user(user)
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserSerializer(user).data,
            'session_key': session_key
        })


class UserRegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        refresh = RefreshToken.for_user(user)
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserSerializer(user).data
        }, status=status.HTTP_201_CREATED)


class SendVerificationCodeView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        phone = request.data.get('phone')
        code_type = request.data.get('type', VerificationCode.CodeType.LOGIN)
        
        import re
        if not re.match(r'^1[3-9]\d{9}$', phone):
            return Response({'error': '请输入有效的手机号'}, status=status.HTTP_400_BAD_REQUEST)
        
        existing = VerificationCode.objects.filter(
            phone=phone,
            type=code_type,
            is_used=False
        ).filter(created_at__gte=timezone.now() - timedelta(minutes=1)).first()
        
        if existing:
            return Response({'error': '验证码发送太频繁，请稍后再试'}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        
        code = ''.join(random.choices('0123456789', k=6))
        
        VerificationCode.objects.create(
            phone=phone,
            code=code,
            type=code_type,
            expires_at=timezone.now() + timedelta(minutes=5),
            ip_address=request.META.get('REMOTE_ADDR'),
            device_id=request.data.get('device_id')
        )
        
        return Response({
            'message': '验证码已发送',
            'code': code
        })


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        member_profile = MemberProfile.objects.filter(user=user).first()
        balance = UserBalance.objects.filter(user=user).first()
        
        data = {
            'user': UserSerializer(user).data,
            'member_profile': MemberProfileSerializer(member_profile).data if member_profile else None,
            'balance': UserBalanceSerializer(balance).data if balance else None
        }
        return Response(data)


class UpdateUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request):
        user = request.user
        serializer = UserSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class MemberLevelListView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        levels = MemberLevel.objects.filter(is_active=True).order_by('level')
        return Response(MemberLevelSerializer(levels, many=True).data)


class UserBalanceView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        balance, created = UserBalance.objects.get_or_create(user=request.user)
        return Response(UserBalanceSerializer(balance).data)


class BalanceTransactionListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        transactions = BalanceTransaction.objects.filter(user=request.user).order_by('-created_at')
        return Response(BalanceTransactionSerializer(transactions, many=True).data)


class RechargePackageListView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        packages = RechargePackage.objects.filter(is_active=True).order_by('sort_order', 'amount')
        return Response(RechargePackageSerializer(packages, many=True).data)


class RechargeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        package_id = request.data.get('package_id')
        amount = request.data.get('amount')
        
        if package_id:
            try:
                package = RechargePackage.objects.get(id=package_id, is_active=True)
                amount = package.amount
                bonus_amount = package.bonus_amount
                bonus_points = package.bonus_points
            except RechargePackage.DoesNotExist:
                return Response({'error': '充值套餐不存在'}, status=status.HTTP_400_BAD_REQUEST)
        elif amount:
            amount = float(amount)
            bonus_amount = 0
            bonus_points = 0
        else:
            return Response({'error': '请选择充值套餐或输入金额'}, status=status.HTTP_400_BAD_REQUEST)
        
        from payment.models import RechargeOrder
        recharge_order = RechargeOrder.objects.create(
            user=request.user,
            amount=amount,
            bonus_amount=bonus_amount,
            payment_method='wechat'
        )
        
        return Response({
            'recharge_no': recharge_order.recharge_no,
            'amount': amount,
            'bonus_amount': bonus_amount,
            'payment_url': f'/pay/recharge/{recharge_order.recharge_no}/'
        })


from django.conf import settings
