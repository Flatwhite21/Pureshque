import os
import requests
from django.db.models import Q
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common import is_admin, iso, number, save_image, sid
from .models import Product

CATEGORIES = {'vegetables', 'meat', 'fish', 'dairy', 'grains', 'fruits', 'nuts_oils', 'drinks', 'bakery_dessert', 'other'}


def product_dict(p):
    return {
        'id': sid(p.id), 'name': p.name, 'description': p.description or '', 'category': p.category,
        'caloriesPer100g': p.calories_per_100g, 'proteinsPer100g': p.proteins_per_100g,
        'fatsPer100g': p.fats_per_100g, 'carbsPer100g': p.carbs_per_100g,
        'isGlobal': p.is_global, 'ownerId': sid(p.owner_id), 'image': p.image or None,
        'source': p.source, 'createdAt': iso(p.created_at),
    }


def can_edit(user, p):
    return is_admin(user) or (p.owner_id == user.id and not p.is_global)


def fill(p, d, user):
    p.name = (d.get('name') or '').strip()
    if not p.name:
        raise ValueError('Укажите название продукта')
    p.description = (d.get('description') or '').strip()
    p.category = d.get('category') if d.get('category') in CATEGORIES else 'other'
    p.calories_per_100g = number(d, 'caloriesPer100g')
    p.proteins_per_100g = number(d, 'proteinsPer100g')
    p.fats_per_100g = number(d, 'fatsPer100g')
    p.carbs_per_100g = number(d, 'carbsPer100g')
    if p.pk is None:
        p.owner = user
        p.is_global = is_admin(user) and bool(d.get('isGlobal'))
        p.source = 'admin' if is_admin(user) else ('external' if d.get('source') == 'external' else 'manual')


class ProductListView(APIView):
    def get(self, request):
        qs = Product.objects.all()
        if not is_admin(request.user):
            qs = qs.filter(Q(is_global=True) | Q(owner=request.user))
        q, cat = request.query_params.get('q'), request.query_params.get('category')
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        if cat and cat != 'all':
            qs = qs.filter(category=cat)
        return Response([product_dict(p) for p in qs.order_by('name')])

    def post(self, request):
        p = Product()
        try:
            fill(p, request.data, request.user)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
        p.save()
        return Response(product_dict(p), status=status.HTTP_201_CREATED)


class ProductDetailView(APIView):
    def _get(self, request, pk):
        p = Product.objects.filter(pk=pk).first()
        if not p:
            return None, Response({'error': 'Продукт не найден'}, status=404)
        if not can_edit(request.user, p):
            return None, Response({'error': 'Нет прав на изменение этого продукта'}, status=403)
        return p, None

    def put(self, request, pk):
        p, bad = self._get(request, pk)
        if bad:
            return bad
        try:
            fill(p, request.data, request.user)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
        p.save()
        return Response(product_dict(p))

    def delete(self, request, pk):
        p, bad = self._get(request, pk)
        if bad:
            return bad
        p.delete()
        return Response(status=204)


class ProductImageView(ProductDetailView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        p, bad = self._get(request, pk)
        if bad:
            return bad
        try:
            p.image = save_image(request.FILES.get('image'))
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
        p.save()
        return Response(product_dict(p))

    def delete(self, request, pk):
        p, bad = self._get(request, pk)
        if bad:
            return bad
        p.image = ''
        p.save()
        return Response(product_dict(p))


class ExternalProductSearchView(APIView):
    """Поиск в Open Food Facts. Результат можно сохранить в свою базу обычным POST /api/products/."""
    def get(self, request):
        q = (request.query_params.get('q') or '').strip()
        if len(q) < 2:
            return Response([])
        try:
            r = requests.get('https://world.openfoodfacts.org/cgi/search.pl', timeout=10, params={
                'search_terms': q, 'search_simple': 1, 'action': 'process', 'json': 1, 'page_size': 15,
                'fields': 'product_name,nutriments', 'lc': 'ru'},
                headers={'User-Agent': os.getenv('OPEN_FOOD_FACTS_USER_AGENT', 'Pureshque/1.0')})
            items = r.json().get('products', [])
        except Exception:
            return Response({'error': 'Внешняя база сейчас недоступна'}, status=502)
        result = []
        for it in items:
            n = it.get('nutriments') or {}
            name = (it.get('product_name') or '').strip()
            if not name or n.get('energy-kcal_100g') is None:
                continue
            result.append({
                'name': name, 'category': 'other', 'source': 'external',
                'caloriesPer100g': round(float(n.get('energy-kcal_100g') or 0), 1),
                'proteinsPer100g': round(float(n.get('proteins_100g') or 0), 1),
                'fatsPer100g': round(float(n.get('fat_100g') or 0), 1),
                'carbsPer100g': round(float(n.get('carbohydrates_100g') or 0), 1),
            })
        return Response(result)
