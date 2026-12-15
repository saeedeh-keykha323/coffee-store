from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
import hashlib, hmac, secrets
import ipaddress
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from apps.accounts.models import OTPChallenge, Address, RecoveryGrant
from apps.accounts.serializers import (
    RegisterSerializer, AddressSerializer, ProfileSerializer, OTPResendSerializer,
    LoginSerializer, OTPVerifySerializer, PasswordRecoveryStartSerializer,
    PasswordRecoveryVerifySerializer, PasswordRecoveryCompleteSerializer,
)
from apps.accounts.validators import normalize_iranian_mobile
from apps.accounts.services.otp import issue_otp, verify_otp, OTPUnavailable, ensure_sms_available
User=get_user_model()

def _source_ip(request):
    """Use proxy-provided client IP only when the immediate peer is trusted."""
    remote_addr = request.META.get('REMOTE_ADDR', '')
    try:
        peer = ipaddress.ip_address(remote_addr)
        trusted = any(peer in ipaddress.ip_network(cidr, strict=False) for cidr in settings.TRUSTED_PROXY_IPS)
    except ValueError:
        trusted = False
    if trusted:
        candidate = request.META.get('HTTP_X_REAL_IP', '').strip()
        try:
            return str(ipaddress.ip_address(candidate)) if candidate else remote_addr or None
        except ValueError:
            return remote_addr or None
    return remote_addr or None

def _set_refresh_cookie(response,token):
    from django.conf import settings
    response.set_cookie(settings.REFRESH_COOKIE_NAME,str(token),httponly=True,secure=settings.REFRESH_COOKIE_SECURE,samesite=settings.REFRESH_COOKIE_SAMESITE,path=settings.REFRESH_COOKIE_PATH,max_age=7*24*3600)
@method_decorator(csrf_protect, name='dispatch')
class RegisterView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='register'
    def post(self,request):
        serializer=RegisterSerializer(data=request.data); serializer.is_valid(raise_exception=True)
        mobile=serializer.validated_data['mobile']; password=serializer.validated_data['password']
        try: ensure_sms_available()
        except OTPUnavailable as exc: return Response({'error':{'code':'otp_unavailable','message':str(exc)}},status=503)
        try:
            with transaction.atomic():
                user=User.objects.filter(mobile=mobile,is_phone_verified=False).first()
                if user is None:
                    user=User.objects.create_user(mobile=mobile,password=password,is_active=False)
        except IntegrityError:
            # A concurrent registration may have inserted this mobile after
            # serializer validation. Re-read the winning pending account.
            user=User.objects.filter(mobile=mobile,is_phone_verified=False).first()
            if user is None:
                return Response({'error':{'code':'mobile_already_registered','message':'این شماره قبلاً ثبت شده است.'}},status=400)
        try: challenge=issue_otp(mobile,OTPChallenge.Purpose.REGISTRATION,_source_ip(request))
        except OTPUnavailable as exc: return Response({'error':{'code':'otp_unavailable','message':str(exc)}},status=503)
        payload={'message':'کد تأیید ارسال شد.','challenge_id':challenge.pk}
        if settings.DEBUG and hasattr(challenge,'_debug_code'): payload['development_otp']=challenge._debug_code
        return Response(payload,status=202)
@method_decorator(csrf_protect, name='dispatch')
class OTPResendView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = 'register'

    def post(self, request):
        serializer = OTPResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        previous = OTPChallenge.objects.filter(
            pk=serializer.validated_data['challenge_id'],
            purpose=OTPChallenge.Purpose.REGISTRATION,
        ).first()
        if previous is None or not User.objects.filter(
            mobile=previous.mobile, is_phone_verified=False, is_active=False,
        ).exists():
            return Response({'error': {'code': 'invalid_challenge', 'message': 'درخواست معتبر نیست.'}}, status=400)
        try:
            ensure_sms_available()
        except OTPUnavailable as exc:
            return Response({'error': {'code': 'otp_unavailable', 'message': str(exc)}}, status=503)
        try:
            challenge = issue_otp(previous.mobile, OTPChallenge.Purpose.REGISTRATION, _source_ip(request))
        except OTPUnavailable as exc:
            return Response({'error': {'code': 'otp_resend_unavailable', 'message': str(exc)}}, status=429)
        payload = {'message': 'در صورت معتبر بودن درخواست، کد جدید ارسال خواهد شد.', 'challenge_id': challenge.pk}
        if settings.DEBUG and hasattr(challenge, '_debug_code'):
            payload['development_otp'] = challenge._debug_code
        return Response(payload, status=202)


@method_decorator(csrf_protect,name='dispatch')
class OTPVerifyView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='otp_verify'
    @transaction.atomic
    def post(self,request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge_id=serializer.validated_data['challenge_id']; code=serializer.validated_data['code']
        try: challenge=OTPChallenge.objects.get(pk=challenge_id,purpose=OTPChallenge.Purpose.REGISTRATION)
        except OTPChallenge.DoesNotExist: return Response({'error':{'code':'invalid_challenge','message':'درخواست معتبر نیست.'}},status=400)
        if not verify_otp(challenge.pk,code,OTPChallenge.Purpose.REGISTRATION): return Response({'error':{'code':'invalid_otp','message':'کد نامعتبر یا منقضی است.'}},status=400)
        try: user=User.objects.get(mobile=challenge.mobile)
        except User.DoesNotExist: return Response({'error':{'code':'invalid_challenge','message':'درخواست معتبر نیست.'}},status=400)
        user.is_phone_verified=True; user.is_active=True; user.save(update_fields=['is_phone_verified','is_active'])
        refresh=RefreshToken.for_user(user); response=Response({'access':str(refresh.access_token)}); _set_refresh_cookie(response,refresh); return response
@method_decorator(csrf_protect,name='dispatch')
class LoginView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]; throttle_scope='login'
    def post(self,request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try: mobile=normalize_iranian_mobile(serializer.validated_data['mobile'])
        except ValueError: return Response({'error':{'code':'invalid_credentials','message':'شماره یا رمز عبور نادرست است.'}},status=400)
        user=authenticate(request,mobile=mobile,password=serializer.validated_data['password'])
        if not user or not user.is_active or not user.is_phone_verified: return Response({'error':{'code':'invalid_credentials','message':'شماره یا رمز عبور نادرست است.'}},status=400)
        refresh=RefreshToken.for_user(user); response=Response({'access':str(refresh.access_token)}); _set_refresh_cookie(response,refresh); return response
class CSRFTokenView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    def get(self,request): return Response({'csrfToken':get_token(request)})
@method_decorator(csrf_protect,name='dispatch')
class RefreshView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='refresh'
    def post(self,request):
        from django.conf import settings
        raw=request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw: return Response({'error':{'code':'refresh_missing','message':'نشست معتبر نیست.'}},status=401)
        try:
            with transaction.atomic():
                old=RefreshToken(raw)
                # SIMPLE_JWT deliberately places the approved public UUID in the claim.
                # Resolve it through public_id, never through the BIGINT primary key.
                user=User.objects.select_for_update().get(public_id=old['user_id'])
                if not user.is_active or not user.is_phone_verified:
                    raise User.DoesNotExist
                old.check_blacklist()
                new=RefreshToken.for_user(user)
                old.blacklist()
        except (TokenError,User.DoesNotExist,KeyError,ValueError): return Response({'error':{'code':'refresh_invalid','message':'نشست منقضی است.'}},status=401)
        response=Response({'access':str(new.access_token)}); _set_refresh_cookie(response,new); return response
@method_decorator(csrf_protect,name='dispatch')
class LogoutView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    def post(self,request):
        from django.conf import settings
        raw=request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try: RefreshToken(raw).blacklist()
            except TokenError: pass
        response=Response(status=204); response.delete_cookie(settings.REFRESH_COOKIE_NAME,path=settings.REFRESH_COOKIE_PATH); return response
@method_decorator(csrf_protect, name='dispatch')
class PasswordRecoveryStartView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='password_recovery'
    def post(self,request):
        serializer = PasswordRecoveryStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Provider availability is checked before looking up the mobile number,
        # so a missing production SMS integration has the same response for
        # registered and unregistered numbers.
        try:
            ensure_sms_available()
        except OTPUnavailable:
            return Response({'error':{'code':'sms_unavailable','message':'سرویس پیامک هنوز پیکربندی نشده است.'}},status=503)
        try:
            mobile=normalize_iranian_mobile(serializer.validated_data['mobile'])
        except ValueError:
            return Response({'message':'در صورت وجود حساب، درخواست بازیابی بررسی خواهد شد.'},status=202)
        if User.objects.filter(mobile=mobile,is_active=True,is_phone_verified=True).exists():
            try:
                challenge=issue_otp(mobile,OTPChallenge.Purpose.PASSWORD_RECOVERY,_source_ip(request))
                if settings.DEBUG and hasattr(challenge,'_debug_code'):
                    return Response({'message':'در صورت وجود حساب، درخواست بازیابی بررسی خواهد شد.','development_otp':challenge._debug_code},status=202)
            except OTPUnavailable:
                # Rate limits and per-number challenge state must not reveal
                # whether the mobile number belongs to an account.
                pass
        return Response({'message':'در صورت وجود حساب، درخواست بازیابی بررسی خواهد شد.'},status=202)

@method_decorator(csrf_protect, name='dispatch')
class PasswordRecoveryVerifyView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='otp_verify'
    @transaction.atomic
    def post(self,request):
        serializer = PasswordRecoveryVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try: mobile=normalize_iranian_mobile(serializer.validated_data['mobile']); challenge=OTPChallenge.objects.filter(mobile=mobile,purpose=OTPChallenge.Purpose.PASSWORD_RECOVERY).latest('created_at')
        except (ValueError, TypeError, OTPChallenge.DoesNotExist): return Response({'error':{'code':'invalid_otp','message':'کد نامعتبر یا منقضی است.'}},status=400)
        if not verify_otp(challenge.pk,serializer.validated_data['code'],OTPChallenge.Purpose.PASSWORD_RECOVERY): return Response({'error':{'code':'invalid_otp','message':'کد نامعتبر یا منقضی است.'}},status=400)
        raw=secrets.token_urlsafe(32); digest=hmac.new(settings.SECRET_KEY.encode('utf-8'), raw.encode('utf-8'), hashlib.sha256).hexdigest()
        try: user=User.objects.get(mobile=mobile,is_active=True,is_phone_verified=True)
        except User.DoesNotExist: return Response({'error':{'code':'invalid_otp','message':'کد نامعتبر یا منقضی است.'}},status=400)
        RecoveryGrant.objects.create(user=user,token_hash=digest,expires_at=timezone.now()+timedelta(minutes=10))
        return Response({'recovery_token':raw})
@method_decorator(csrf_protect, name='dispatch')
class PasswordRecoveryCompleteView(APIView):
    authentication_classes = []
    permission_classes=[AllowAny]
    throttle_scope='password_recovery'
    def post(self,request):
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError
        serializer = PasswordRecoveryCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw=serializer.validated_data['recovery_token']
        digest=hmac.new(settings.SECRET_KEY.encode('utf-8'), raw.encode('utf-8'), hashlib.sha256).hexdigest()
        with transaction.atomic():
            grant=RecoveryGrant.objects.select_for_update().select_related('user').filter(token_hash=digest,consumed_at__isnull=True,expires_at__gt=timezone.now()).first()
            if not grant: return Response({'error':{'code':'invalid_token','message':'درخواست معتبر نیست.'}},status=400)
            password=serializer.validated_data['password']
            try: validate_password(password,grant.user)
            except ValidationError as exc: return Response({'error':{'code':'invalid_password','message':exc.messages}},status=400)
            grant.user.set_password(password); grant.user.save(update_fields=['password'])
            from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
            for token in OutstandingToken.objects.filter(user=grant.user): BlacklistedToken.objects.get_or_create(token=token)
            grant.consumed_at=timezone.now(); grant.save(update_fields=['consumed_at'])
        return Response({'message':'رمز عبور تغییر کرد.'})
class MeView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request): return Response({'id':str(request.user.public_id),'mobile':request.user.mobile,'first_name':request.user.first_name,'last_name':request.user.last_name,'email':request.user.email,'is_phone_verified':request.user.is_phone_verified})
    def patch(self,request):
        serializer=ProfileSerializer(data=request.data,partial=True)
        serializer.is_valid(raise_exception=True)
        for field,value in serializer.validated_data.items(): setattr(request.user,field,value)
        request.user.save(update_fields=[*serializer.validated_data.keys()])
        return self.get(request)
class AddressViewSet(viewsets.ModelViewSet):
    serializer_class=AddressSerializer
    permission_classes=[IsAuthenticated]
    lookup_field='public_id'

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_create(self,serializer):
        User.objects.select_for_update().get(pk=self.request.user.pk)
        if serializer.validated_data.get('is_default'):
            Address.objects.filter(user=self.request.user).update(is_default=False)
        serializer.save(user=self.request.user)

    @transaction.atomic
    def perform_update(self,serializer):
        User.objects.select_for_update().get(pk=self.request.user.pk)
        locked_address = Address.objects.select_for_update().get(
            pk=serializer.instance.pk, user=self.request.user,
        )
        serializer.instance = locked_address
        if serializer.validated_data.get('is_default'):
            Address.objects.filter(user=self.request.user).exclude(pk=locked_address.pk).update(is_default=False)
        serializer.save()

    @transaction.atomic
    def perform_destroy(self, instance):
        User.objects.select_for_update().get(pk=self.request.user.pk)
        locked_address = Address.objects.select_for_update().get(
            pk=instance.pk, user=self.request.user,
        )
        locked_address.delete()
