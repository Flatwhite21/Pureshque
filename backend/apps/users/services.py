"""Вспомогательные функции: телефоны, SMS-коды, письма."""
import hashlib
import random
import re
from datetime import timedelta

import requests
from django.conf import settings
from django.core.mail import send_mail
from django.contrib.auth.tokens import default_token_generator
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import PhoneCode

PLACEHOLDER_DOMAINS = ('phone.local', 'vk.local', 'yandex.local')
CODE_TTL = timedelta(minutes=10)
RESEND_PAUSE = 60  # секунд между запросами кода
MAX_ATTEMPTS = 5


def has_real_email(email):
    return bool(email) and not email.lower().endswith(PLACEHOLDER_DOMAINS)


def normalize_phone(raw):
    """'8 (999) 123-45-67' -> '+79991234567'. Возвращает None, если это не телефон."""
    if not raw or re.search(r'[A-Za-zА-Яа-я@]', raw):
        return None
    digits = re.sub(r'\D', '', raw)
    if len(digits) == 11 and digits[0] in '78':
        return '+7' + digits[1:]
    if len(digits) == 10:
        return '+7' + digits
    if 11 <= len(digits) <= 15:
        return '+' + digits
    return None


def _hash(code):
    return hashlib.sha256((code + settings.SECRET_KEY).encode()).hexdigest()


def send_sms(phone, text):
    """True — SMS реально отправлена. Без ключа SMS.ru код только печатается в консоль."""
    if not settings.SMS_RU_API_ID:
        print(f'[SMS → {phone}] {text}')
        return False
    try:
        r = requests.get('https://sms.ru/sms/send', timeout=10, params={
            'api_id': settings.SMS_RU_API_ID, 'to': phone.lstrip('+'), 'msg': text, 'json': 1}).json()
        return r.get('status') == 'OK'
    except Exception as e:
        print('SMS.ru:', e)
        return False


def issue_code(phone, purpose, user=None):
    """Возвращает (ошибка, отправлено, код для режима разработки)."""
    last = PhoneCode.objects.filter(phone=phone).order_by('-created_at').first()
    if last:
        wait = RESEND_PAUSE - (timezone.now() - last.created_at).total_seconds()
        if wait > 0:
            return f'Повторно запросить код можно через {int(wait) + 1} с', False, None
    code = f'{random.randint(0, 999999):06d}'
    PhoneCode.objects.filter(phone=phone).delete()
    PhoneCode.objects.create(phone=phone, code_hash=_hash(code), purpose=purpose, user=user)
    sent = send_sms(phone, f'Pureshque: код подтверждения {code}')
    return None, sent, (code if (not sent and settings.DEBUG) else None)


def check_code(phone, code, purpose):
    """Возвращает текст ошибки или None, если код верный (использованный код удаляется)."""
    row = PhoneCode.objects.filter(phone=phone, purpose=purpose).order_by('-created_at').first()
    if not row or timezone.now() - row.created_at > CODE_TTL:
        return 'Код не найден или устарел — запросите новый'
    if row.attempts >= MAX_ATTEMPTS:
        return 'Слишком много попыток — запросите новый код'
    if row.code_hash != _hash((code or '').strip()):
        row.attempts += 1
        row.save(update_fields=['attempts'])
        return 'Неверный код'
    row.delete()
    return None


def send_link_mail(user, subject, param, text):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = f'{settings.FRONTEND_URL}/?{param}={uid}:{token}'
    try:
        send_mail(subject, f'{text}\n\n{link}\n\nКоманда Pureshque', settings.DEFAULT_FROM_EMAIL,
                  [user.email], fail_silently=False)
    except Exception as e:  # SMTP не настроен — не ломаем регистрацию
        print('Не удалось отправить письмо:', e, '\nСсылка:', link)
