import gzip
import os
import re
from datetime import datetime
from django.conf import settings
from django.core.management import call_command
from django.db.models import Q

import requests
from openpyxl import Workbook
from openpyxl.styles import Font

from apps.recipes.models import Recipe
from .models import Backup

DUMP_EXCLUDE = ['contenttypes', 'auth.permission', 'sessions', 'admin.logentry', 'exports.backup']


def recipes_workbook(user, only_mine=False):
    qs = Recipe.objects.prefetch_related('ingredients').select_related('author')
    if only_mine:
        qs = qs.filter(author=user)
    elif not (user.role == 'admin' or user.is_superuser):
        qs = qs.filter(Q(is_public=True) | Q(author=user))
    wb = Workbook()
    ws = wb.active
    ws.title = 'Рецепты'
    head = ['Название', 'Автор', 'Порций', 'Вес, г', 'Ккал всего', 'Б всего', 'Ж всего', 'У всего',
            'Ккал/100г', 'Б/100г', 'Ж/100г', 'У/100г', 'Ккал/порция', 'Б/порция', 'Ж/порция', 'У/порция', 'Ингредиенты']
    ws.append(head)
    ws2 = wb.create_sheet('Ингредиенты')
    ws2.append(['Рецепт', 'Продукт', 'Вес, г', 'Ккал', 'Белки', 'Жиры', 'Углеводы'])
    for r in qs.order_by('title'):
        ws.append([r.title, r.author.first_name if r.author else '', r.servings, r.total_weight_g, r.total_calories,
                   r.total_proteins, r.total_fats, r.total_carbs, r.calories_per_100g, r.proteins_per_100g,
                   r.fats_per_100g, r.carbs_per_100g, r.calories_per_serving, r.proteins_per_serving,
                   r.fats_per_serving, r.carbs_per_serving,
                   '; '.join(f'{i.product_name} ({i.amount_g:g} г)' for i in r.ingredients.all())])
        for i in r.ingredients.all():
            ws2.append([r.title, i.product_name, i.amount_g, i.calories, i.proteins, i.fats, i.carbs])
    for sheet in (ws, ws2):
        for c in sheet[1]:
            c.font = Font(bold=True)
        for col in sheet.columns:
            sheet.column_dimensions[col[0].column_letter].width = min(48, max(10, max(len(str(c.value or '')) for c in col) + 2))
    return wb


def upload_to_yandex_disk(path, filename):
    """True, если файл загружен. Без токена просто возвращает False."""
    token = os.getenv('YANDEX_DISK_OAUTH_TOKEN') or os.getenv('YANDEX_DISK_TOKEN') or ''
    if not token or 'example' in token or 'mock' in token:
        return False
    folder = os.getenv('YANDEX_DISK_BACKUP_FOLDER', '/Backups/Pureshque/').rstrip('/')
    headers = {'Authorization': f'OAuth {token}'}
    api = 'https://cloud-api.yandex.net/v1/disk/resources'
    try:
        current = ''
        for part in [p for p in folder.split('/') if p]:  # создаём вложенные папки по очереди
            current += '/' + part
            requests.put(api, params={'path': current}, headers=headers, timeout=15)
        r = requests.get(f'{api}/upload', params={'path': f'{folder}/{filename}', 'overwrite': 'true'},
                         headers=headers, timeout=15)
        r.raise_for_status()
        with open(path, 'rb') as f:
            requests.put(r.json()['href'], data=f, timeout=120).raise_for_status()
        return True
    except Exception as e:
        print('Яндекс.Диск:', e)
        return False


def create_backup(user=None):
    """Дамп всей БД (dumpdata → json.gz) — работает и с SQLite, и с PostgreSQL."""
    settings.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"pureshque_backup_{datetime.now():%Y%m%d_%H%M%S}.json.gz"
    path = settings.BACKUP_DIR / filename
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        call_command('dumpdata', exclude=DUMP_EXCLUDE, use_natural_foreign_keys=True,
                     use_natural_primary_keys=True, stdout=f)
    synced = upload_to_yandex_disk(path, filename)
    return Backup.objects.create(created_by=user, filename=filename, size_mb=round(path.stat().st_size / 1048576, 2),
                                 status='synced_yandex_disk' if synced else 'created')


def restore_backup(backup):
    """Полная замена данных содержимым копии (сами записи о копиях сохраняются)."""
    path = settings.BACKUP_DIR / backup.filename
    if not re.fullmatch(r'pureshque_backup_[\d_]+\.json\.gz', backup.filename) or not path.exists():
        raise FileNotFoundError('Файл копии не найден на сервере')
    snapshot = list(Backup.objects.values())
    call_command('flush', interactive=False, verbosity=0)
    call_command('loaddata', str(path), verbosity=0)
    from django.contrib.auth import get_user_model
    existing = set(get_user_model().objects.values_list('id', flat=True))
    for s in snapshot:
        if s['created_by_id'] not in existing:
            s['created_by_id'] = None
        if s['id'] == backup.id:
            s['status'] = 'restored'
    Backup.objects.bulk_create([Backup(**s) for s in snapshot])
