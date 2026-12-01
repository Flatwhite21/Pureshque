import base64
import hashlib
import os
import secrets

import requests
from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_decode
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common import IsAdminRole, iso, sid
from .models import Profile, User
from .services import (check_code, has_real_email, issue_code, normalize_phone, send_link_mail)


def err(msg, code=status.HTTP_400_BAD_REQUEST):
    return Response({'error': msg}, status=code)


def user_dict(u):
    return {
        'id': sid(u.id), 'email': u.email if has_real_email(u.email) else '',
        'firstName': u.first_name, 'lastName': u.last_name,
        'role': 'admin' if (u.role == 'admin' or u.is_superuser) else 'user',
        'provider': u.provider, 'isActive': u.is_active, 'emailVerified': u.email_verified,
        'phone': u.phone or '', 'phoneVerified': u.phone_verified, 'hasPassword': u.has_usable_password(),
        'dateJoined': iso(u.date_joined), 'lastLogin': iso(u.last_login or u.date_joined),
        'avatarUrl': u.avatar.url if u.avatar else None,
    }


def profile_dict(p):
    return {
        'userId': sid(p.user_id), 'gender': p.gender, 'age': p.age, 'heightCm': p.height_cm,
        'weightKg': p.weight_kg, 'activityLevel': p.activity_level, 'goal': p.goal,
        'dailyCalorieNorm': p.daily_calorie_norm, 'dailyProteinNorm': p.daily_protein_norm,
        'dailyFatNorm': p.daily_fat_norm, 'dailyCarbNorm': p.daily_carb_norm,
        'timezone': p.timezone, 'updatedAt': iso(p.updated_at),
    }


def get_profile(user):
    profile, created = Profile.objects.get_or_create(user=user)
    if created:
        profile.calculate_mifflin_st_jeor()
    return profile


def auth_payload(user):
    refresh = RefreshToken.for_user(user)
    update_last_login(None, user)
    return {
        'access': str(refresh.access_token), 'refresh': str(refresh),
        'user': user_dict(user), 'profile': profile_dict(get_profile(user)),
    }


def user_from_token(value):
    try:
        uid, token = (value or '').split(':', 1)
        user = User.objects.get(pk=urlsafe_base64_decode(uid).decode())
    except Exception:
        return None
    return user if default_token_generator.check_token(user, token) else None


def find_user(login):
    """Ищет по email или телефону (запасной вариант — внутренний логин, например admin)."""
    login = (login or '').strip()
    if '@' in login:
        return User.objects.filter(email__iexact=login).first()
    phone = normalize_phone(login)
    if phone:
        return User.objects.filter(phone=phone).first()
    return User.objects.filter(username__iexact=login).first()


def check_new_password(password, confirm):
    if len(password or '') < 6:
        return 'Пароль должен быть не короче 6 символов'
    if password != confirm:
        return 'Пароли не совпадают'
    return None


def create_social_user(email, first, last, provider):
    user = User.objects.create_user(username=email, email=email, first_name=first or 'Пользователь',
                                    last_name=last or '', provider=provider, email_verified=True)
    user.set_unusable_password()
    user.save()
    return user


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        d = request.data
        email = (d.get('email') or '').strip().lower()
        password = d.get('password') or ''
        if '@' not in email or '.' not in email.split('@')[-1]:
            return err('Укажите корректный email')
        if not (d.get('firstName') or '').strip():
            return err('Укажите имя')
        bad = check_new_password(password, d.get('passwordConfirm'))
        if bad:
            return err(bad)
        if User.objects.filter(email__iexact=email).exists():
            return err('Пользователь с таким email уже существует')
        user = User.objects.create_user(
            username=email, email=email, password=password,
            first_name=d['firstName'].strip(), last_name=(d.get('lastName') or '').strip())
        get_profile(user)
        send_link_mail(user, 'Подтверждение регистрации в Pureshque', 'confirm',
                       'Чтобы подтвердить email, перейдите по ссылке:')
        return Response(auth_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        login = request.data.get('email') or request.data.get('login') or ''
        user = find_user(login)
        if not user or not user.check_password(request.data.get('password') or ''):
            return err('Неверный email, телефон или пароль', status.HTTP_401_UNAUTHORIZED)
        if not user.is_active:
            return err('Аккаунт заблокирован администратором', status.HTTP_403_FORBIDDEN)
        return Response(auth_payload(user))


class PhoneRequestView(APIView):
    """Шаг 1 входа по телефону: отправить код в SMS."""
    permission_classes = [AllowAny]

    def post(self, request):
        phone = normalize_phone(request.data.get('phone'))
        if not phone:
            return err('Введите номер телефона, например +7 999 123-45-67')
        error, sent, debug = issue_code(phone, 'login')
        if error:
            return err(error, status.HTTP_429_TOO_MANY_REQUESTS)
        return Response({'ok': True, 'phone': phone, 'sent': sent, 'debugCode': debug})


class PhoneVerifyView(APIView):
    """Шаг 2: проверить код. Нет аккаунта с таким номером — он создаётся."""
    permission_classes = [AllowAny]

    def post(self, request):
        phone = normalize_phone(request.data.get('phone'))
        if not phone:
            return err('Введите номер телефона')
        bad = check_code(phone, request.data.get('code'), 'login')
        if bad:
            return err(bad)
        user = User.objects.filter(phone=phone).first()
        if not user:
            digits = phone.lstrip('+')
            user = User.objects.create_user(
                username=f'phone{digits}', email=f'phone{digits}@phone.local',
                first_name=(request.data.get('firstName') or 'Пользователь').strip(), provider='phone',
                phone=phone, phone_verified=True)
            user.set_unusable_password()
            user.save()
        if not user.is_active:
            return err('Аккаунт заблокирован администратором', status.HTTP_403_FORBIDDEN)
        return Response(auth_payload(user))


class MeView(APIView):
    def get(self, request):
        return Response({'user': user_dict(request.user), 'profile': profile_dict(get_profile(request.user))})


class ConfirmEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        user = user_from_token(request.data.get('token'))
        if not user:
            return err('Ссылка недействительна или устарела')
        user.email_verified = True
        user.save(update_fields=['email_verified'])
        return Response({'ok': True})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        user = User.objects.filter(email__iexact=(request.data.get('email') or '').strip()).first()
        if user and user.is_active:
            send_link_mail(user, 'Восстановление пароля Pureshque', 'reset',
                           'Чтобы задать новый пароль, перейдите по ссылке:')
        return Response({'ok': True})  # всегда 200, чтобы не раскрывать, есть ли такой email


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        user = user_from_token(request.data.get('token'))
        password = request.data.get('password') or ''
        if not user:
            return err('Ссылка недействительна или устарела')
        bad = check_new_password(password, request.data.get('passwordConfirm', password))
        if bad:
            return err(bad)
        user.set_password(password)
        user.save()
        return Response({'ok': True})


class ProfileView(APIView):
    def get(self, request):
        return Response(profile_dict(get_profile(request.user)))

    def put(self, request):
        p, d = get_profile(request.user), request.data
        try:
            for key, attr, cast in [
                ('gender', 'gender', str), ('age', 'age', int), ('heightCm', 'height_cm', float),
                ('weightKg', 'weight_kg', float), ('activityLevel', 'activity_level', str), ('goal', 'goal', str),
                ('dailyCalorieNorm', 'daily_calorie_norm', int), ('dailyProteinNorm', 'daily_protein_norm', float),
                ('dailyFatNorm', 'daily_fat_norm', float), ('dailyCarbNorm', 'daily_carb_norm', float),
                ('timezone', 'timezone', str),
            ]:
                if key in d and d[key] not in (None, ''):
                    setattr(p, attr, cast(d[key]))
        except (TypeError, ValueError):
            return err('Некорректные значения в профиле')
        p.save()
        u = request.user
        if d.get('firstName'):
            u.first_name = d['firstName']
        if 'lastName' in d:
            u.last_name = d['lastName'] or ''
        u.save()
        return Response(profile_dict(p))


class NormView(APIView):
    """Пересчитать норму по формуле Миффлина-Сан Жеора и сохранить."""
    def get(self, request):
        p = get_profile(request.user)
        p.calculate_mifflin_st_jeor()
        return Response(profile_dict(p))


# ---------- Вход через ВК ID и Яндекс ID ----------
def _oauth_cfg(provider):
    p = provider.upper()
    cid, secret = os.getenv(f'{p}_CLIENT_ID', ''), os.getenv(f'{p}_CLIENT_SECRET', '')
    redirect = os.getenv(f'{p}_REDIRECT_URI', f'{settings.FRONTEND_URL}/auth/{provider}/callback')
    if not cid or not secret:
        return None
    return cid, secret, redirect


NAMES = {'vk': 'ВКонтакте', 'yandex': 'Яндекс'}


class OAuthUrlView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, provider):
        if provider not in NAMES:
            return err('Неизвестная соцсеть', 404)
        cfg = _oauth_cfg(provider)
        if not cfg:
            return err(f'Вход через {NAMES[provider]} не настроен: укажите {provider.upper()}_CLIENT_ID и '
                       f'{provider.upper()}_CLIENT_SECRET в файле .env', status.HTTP_501_NOT_IMPLEMENTED)
        cid, _, redirect = cfg
        if provider == 'yandex':
            return Response({'url': f'https://oauth.yandex.ru/authorize?response_type=code&client_id={cid}'
                                    f'&redirect_uri={redirect}'})
        # VK ID требует PKCE: verifier возвращается в браузер и приходит обратно вместе с кодом
        verifier = secrets.token_urlsafe(48)[:64]
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        state = secrets.token_urlsafe(16)
        url = (f'https://id.vk.com/authorize?response_type=code&client_id={cid}&redirect_uri={redirect}'
               f'&state={state}&code_challenge={challenge}&code_challenge_method=S256&scope=email')
        return Response({'url': url, 'verifier': verifier, 'state': state})


def _yandex_profile(code, cid, secret):
    t = requests.post('https://oauth.yandex.ru/token', timeout=10, data={
        'grant_type': 'authorization_code', 'code': code, 'client_id': cid, 'client_secret': secret}).json()
    info = requests.get('https://login.yandex.ru/info?format=json', timeout=10,
                        headers={'Authorization': f"OAuth {t['access_token']}"}).json()
    email = (info.get('default_email') or '').lower() or f"yandex{info['id']}@yandex.local"
    return email, info.get('first_name'), info.get('last_name')


def _vk_profile(data, cid, redirect):
    t = requests.post('https://id.vk.com/oauth2/auth', timeout=10, data={
        'grant_type': 'authorization_code', 'code': data['code'], 'code_verifier': data['verifier'],
        'client_id': cid, 'device_id': data['deviceId'], 'redirect_uri': redirect, 'state': data['state']}).json()
    u = requests.post('https://id.vk.com/oauth2/user_info', timeout=10, data={
        'client_id': cid, 'access_token': t['access_token']}).json()['user']
    email = (u.get('email') or '').lower() or f"vk{u['user_id']}@vk.local"
    return email, u.get('first_name'), u.get('last_name')


class OAuthLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, provider):
        cfg = _oauth_cfg(provider) if provider in NAMES else None
        d = request.data
        if not cfg or not d.get('code'):
            return err('Вход через соцсеть не настроен или не передан код авторизации')
        cid, secret, redirect = cfg
        try:
            email, first, last = (_yandex_profile(d['code'], cid, secret) if provider == 'yandex'
                                  else _vk_profile(d, cid, redirect))
        except Exception:
            return err('Не удалось войти через ' + NAMES[provider], status.HTTP_502_BAD_GATEWAY)
        user = User.objects.filter(email__iexact=email).first() or create_social_user(email, first, last, provider)
        if not user.is_active:
            return err('Аккаунт заблокирован администратором', status.HTTP_403_FORBIDDEN)
        return Response(auth_payload(user))


# ---------- Настройки аккаунта (имя, email, телефон, пароль, аватар) ----------
class AccountView(APIView):
    def get(self, request):
        return Response(user_dict(request.user))

    def put(self, request):
        u, d = request.user, request.data
        first, last = (d.get('firstName') or '').strip(), (d.get('lastName') or '').strip()
        if not first:
            return err('Имя не может быть пустым')
        u.first_name, u.last_name = first, last
        email = (d.get('email') or '').strip().lower()
        old = u.email
        if email and email != old.lower():
            if '@' not in email or '.' not in email.split('@')[-1]:
                return err('Укажите корректный email')
            if User.objects.filter(email__iexact=email).exclude(pk=u.pk).exists():
                return err('Этот email уже используется другим аккаунтом')
            if u.username.lower() == old.lower():
                u.username = email
            u.email, u.email_verified = email, False
        u.save()
        if u.email != old:
            send_link_mail(u, 'Подтверждение нового email в Pureshque', 'confirm',
                           'Чтобы подтвердить новый email, перейдите по ссылке:')
        return Response(user_dict(u))


class ResendConfirmationView(APIView):
    def post(self, request):
        u = request.user
        if not has_real_email(u.email):
            return err('Сначала укажите email')
        send_link_mail(u, 'Подтверждение email в Pureshque', 'confirm', 'Чтобы подтвердить email, перейдите по ссылке:')
        return Response({'ok': True})


class ChangePasswordView(APIView):
    def post(self, request):
        u, d = request.user, request.data
        if u.has_usable_password() and not u.check_password(d.get('oldPassword') or ''):
            return err('Текущий пароль указан неверно')
        bad = check_new_password(d.get('newPassword'), d.get('confirmPassword'))
        if bad:
            return err(bad)
        u.set_password(d['newPassword'])
        u.save()
        return Response(auth_payload(u))  # новый токен, чтобы пользователь остался в системе


class AccountPhoneView(APIView):
    """POST ?step=request — отправить код на номер; POST ?step=confirm — подтвердить; DELETE — отвязать."""
    def post(self, request):
        phone = normalize_phone(request.data.get('phone'))
        if not phone:
            return err('Введите номер телефона, например +7 999 123-45-67')
        if User.objects.filter(phone=phone).exclude(pk=request.user.pk).exists():
            return err('Этот номер уже привязан к другому аккаунту')
        if request.query_params.get('step') == 'confirm':
            bad = check_code(phone, request.data.get('code'), 'confirm')
            if bad:
                return err(bad)
            request.user.phone, request.user.phone_verified = phone, True
            request.user.save()
            return Response(user_dict(request.user))
        error, sent, debug = issue_code(phone, 'confirm', request.user)
        if error:
            return err(error, status.HTTP_429_TOO_MANY_REQUESTS)
        return Response({'ok': True, 'phone': phone, 'sent': sent, 'debugCode': debug})

    def delete(self, request):
        u = request.user
        if not (has_real_email(u.email) and u.has_usable_password()):
            return err('Нельзя отвязать телефон: это ваш единственный способ входа. Сначала добавьте email и пароль')
        u.phone, u.phone_verified = None, False
        u.save()
        return Response(user_dict(u))


class AvatarView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        f = request.FILES.get('image')
        if not f or not (f.content_type or '').startswith('image/'):
            return err('Выберите файл изображения')
        if f.size > 5 * 1024 * 1024:
            return err('Размер изображения не больше 5 МБ')
        request.user.avatar = f
        request.user.save()
        return Response(user_dict(request.user))

    def delete(self, request):
        request.user.avatar = None
        request.user.save()
        return Response(user_dict(request.user))


# ---------- Управление пользователями (админ) ----------
class AdminUsersView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response([user_dict(u) for u in User.objects.order_by('id')])


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            return err('Пользователь не найден', 404)
        if user.pk == request.user.pk:
            return err('Нельзя изменить собственный аккаунт')
        if 'isActive' in request.data:
            user.is_active = bool(request.data['isActive'])
        if request.data.get('role') in ('user', 'admin'):
            user.role = request.data['role']
        user.save()
        return Response(user_dict(user))

    def delete(self, request, pk):
        if str(pk) == str(request.user.pk):
            return err('Нельзя удалить самого себя')
        User.objects.filter(pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
