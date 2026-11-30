import os
import uuid
from django.conf import settings
from django.core.files.storage import default_storage
from rest_framework.permissions import BasePermission


def is_admin(user):
    return bool(user and user.is_authenticated and (user.role == 'admin' or user.is_superuser))


class IsAdminRole(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


def iso(dt):
    return dt.isoformat() if dt else None


def sid(value):
    return str(value) if value is not None else None


def to_int(value):
    """'12' -> 12, 'prod-1' -> None"""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def number(data, key, default=None, minimum=0):
    raw = data.get(key, default)
    if raw in (None, ''):
        raise ValueError(f'Поле «{key}» обязательно')
    value = float(raw)
    if value < minimum:
        raise ValueError(f'Поле «{key}» не может быть меньше {minimum}')
    return value


def save_image(file):
    """Сохраняет загруженную картинку в MEDIA_ROOT и возвращает URL."""
    if not file:
        raise ValueError('Файл не передан')
    if not (file.content_type or '').startswith('image/'):
        raise ValueError('Можно загружать только изображения')
    if file.size > 5 * 1024 * 1024:
        raise ValueError('Размер изображения не больше 5 МБ')
    ext = os.path.splitext(file.name)[1].lower() or '.jpg'
    name = default_storage.save(f'images/{uuid.uuid4().hex}{ext}', file)
    return settings.MEDIA_URL + name
