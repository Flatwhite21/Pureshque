import os
import requests
from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db.models import Q
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common import IsAdminRole, iso, sid
from .models import Profile, User


def err(msg, code=status.HTTP_400_BAD_REQUEST):
    return Response({'error': msg}, status=code)


def user_dict(u):
    return {
        'id': sid(u.id), 'email': u.email, 'firstName': u.first_name, 'lastName': u.last_name,
        'role': 'admin' if (u.role == 'admin' or u.is_superuser) else 'user',
        'provider': u.provider, 'isActive': u.is_active, 'emailVerified': u.email_verified,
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


def send_link_mail(user, subject, param, text):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f'{settings.FRONTEND_URL}/?{param}={uid}:{token}'
    try:
        send_mail(subject, f'{text}\n\n{link}\n\nКоманда Pureshque', settings.DEFAULT_FROM_EMAIL,
                  [user.email], fail_silently=False)
    except Exception as e:  # SMTP не настроен — не ломаем регистрацию
        print('Не удалось отправить письмо:', e, '\nСсылка:', link)


def user_from_token(value):
    try:
        uid, token = (value or '').split(':', 1)
        user = User.objects.get(pk=urlsafe_base64_decode(uid).decode())
    except Exception:
        return None
    return user if default_token_generator.check_token(user, token) else None


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        d = request.data
        email = (d.get('email') or '').strip().lower()
        password = d.get('password') or ''
        if '@' not in email:
            return err('Укажите корректный email')
        if len(password) < 6:
            return err('Пароль должен быть не короче 6 символов')
        if User.objects.filter(email__iexact=email).exists():
            return err('Пользователь с таким email уже существует')
        user = User.objects.create_user(
            username=email, email=email, password=password,
            first_name=(d.get('firstName') or 'Пользователь').strip(),
            last_name=(d.get('lastName') or '').strip())
        get_profile(user)
        send_link_mail(user, 'Подтверждение регистрации в Pureshque', 'confirm',
                       'Чтобы подтвердить email, перейдите по ссылке:')
        return Response(auth_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        login = (request.data.get('email') or request.data.get('login') or '').strip()
        password = request.data.get('password') or ''
        user = User.objects.filter(Q(email__iexact=login) | Q(username__iexact=login)).first()
        if not user or not user.check_password(password):
            return err('Неверный логин или пароль', status.HTTP_401_UNAUTHORIZED)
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
        if len(password) < 6:
            return err('Пароль должен быть не короче 6 символов')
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


# ---------- OAuth (Яндекс / ВК) ----------
def _oauth_cfg(provider):
    p = provider.upper()
    cid, secret = os.getenv(f'{p}_CLIENT_ID', ''), os.getenv(f'{p}_CLIENT_SECRET', '')
    redirect = os.getenv(f'{p}_REDIRECT_URI', f'{settings.FRONTEND_URL}/auth/{provider}/callback')
    if not cid or not secret or 'here' in cid or 'here' in secret:
        return None
    return cid, secret, redirect


class OAuthUrlView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, provider):
        cfg = _oauth_cfg(provider) if provider in ('yandex', 'vk') else None
        if not cfg:
            return err('Вход через эту соцсеть не настроен (см. .env)', status.HTTP_501_NOT_IMPLEMENTED)
        cid, _, redirect = cfg
        if provider == 'yandex':
            url = f'https://oauth.yandex.ru/authorize?response_type=code&client_id={cid}&redirect_uri={redirect}'
        else:
            url = f'https://oauth.vk.com/authorize?client_id={cid}&redirect_uri={redirect}&response_type=code&scope=email&v=5.131'
        return Response({'url': url})


class OAuthLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, provider):
        cfg = _oauth_cfg(provider) if provider in ('yandex', 'vk') else None
        code = request.data.get('code')
        if not cfg or not code:
            return err('OAuth не настроен или не передан code')
        cid, secret, redirect = cfg
        try:
            if provider == 'yandex':
                t = requests.post('https://oauth.yandex.ru/token', timeout=10, data={
                    'grant_type': 'authorization_code', 'code': code, 'client_id': cid, 'client_secret': secret}).json()
                info = requests.get('https://login.yandex.ru/info?format=json', timeout=10,
                                    headers={'Authorization': f"OAuth {t['access_token']}"}).json()
                email = (info.get('default_email') or '').lower()
                first, last = info.get('first_name') or 'Пользователь', info.get('last_name') or ''
            else:
                t = requests.get('https://oauth.vk.com/access_token', timeout=10, params={
                    'client_id': cid, 'client_secret': secret, 'redirect_uri': redirect, 'code': code}).json()
                email = (t.get('email') or '').lower()
                u = requests.get('https://api.vk.com/method/users.get', timeout=10, params={
                    'user_ids': t['user_id'], 'access_token': t['access_token'], 'v': '5.131'}).json()['response'][0]
                first, last = u.get('first_name') or 'Пользователь', u.get('last_name') or ''
                email = email or f"vk{t['user_id']}@vk.local"
        except Exception:
            return err('Не удалось войти через соцсеть', status.HTTP_502_BAD_GATEWAY)
        if not email:
            return err('Соцсеть не вернула email')
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            user = User.objects.create_user(username=email, email=email, first_name=first, last_name=last,
                                            provider=provider, email_verified=True)
            user.set_unusable_password()
            user.save()
        if not user.is_active:
            return err('Аккаунт заблокирован администратором', status.HTTP_403_FORBIDDEN)
        return Response(auth_payload(user))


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
