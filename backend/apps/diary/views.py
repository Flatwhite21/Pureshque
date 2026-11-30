import datetime
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common import iso, number, sid, to_int
from apps.products.models import Product
from apps.recipes.models import Recipe
from apps.users.views import get_profile
from .models import DiaryEntry, WeightEntry

MEALS = {'breakfast', 'lunch', 'dinner', 'snack'}


def entry_dict(e):
    return {
        'id': sid(e.id), 'userId': sid(e.user_id), 'date': e.date.isoformat(), 'mealType': e.meal_type,
        'productId': sid(e.product_id), 'productName': e.product_name, 'recipeId': sid(e.recipe_id),
        'amountG': e.amount_g, 'servings': e.servings, 'calories': e.calories, 'proteins': e.proteins,
        'fats': e.fats, 'carbs': e.carbs, 'image': e.image or None, 'createdAt': iso(e.created_at),
    }


def weight_dict(w):
    return {'id': sid(w.id), 'userId': sid(w.user_id), 'date': w.date.isoformat(), 'weightKg': w.weight_kg, 'note': w.note}


def parse_date(value):
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError('Дата должна быть в формате ГГГГ-ММ-ДД')


class DiaryListView(APIView):
    """GET ?from=&to= — история питания за период; POST — добавить блюдо/продукт."""
    def get(self, request):
        qs = DiaryEntry.objects.filter(user=request.user)
        try:
            if request.query_params.get('from'):
                qs = qs.filter(date__gte=parse_date(request.query_params['from']))
            if request.query_params.get('to'):
                qs = qs.filter(date__lte=parse_date(request.query_params['to']))
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
        return Response([entry_dict(e) for e in qs.order_by('-date', '-created_at')])

    def post(self, request):
        d = request.data
        try:
            e = DiaryEntry(user=request.user, date=parse_date(d.get('date')))
            if d.get('mealType') not in MEALS:
                raise ValueError('Неизвестный приём пищи')
            e.meal_type = d['mealType']
            e.product = Product.objects.filter(pk=to_int(d.get('productId'))).first()
            e.recipe = Recipe.objects.filter(pk=to_int(d.get('recipeId'))).first()
            e.product_name = (d.get('productName') or (e.product.name if e.product else '') or (e.recipe.title if e.recipe else '')).strip()
            if not e.product_name:
                raise ValueError('Укажите название')
            e.amount_g = float(d['amountG']) if d.get('amountG') not in (None, '') else None
            e.servings = float(d['servings']) if d.get('servings') not in (None, '') else None
            e.calories, e.proteins = number(d, 'calories'), number(d, 'proteins')
            e.fats, e.carbs = number(d, 'fats'), number(d, 'carbs')
            e.image = d.get('image') or (e.recipe.image if e.recipe else '') or (e.product.image if e.product else '') or ''
        except ValueError as ex:
            return Response({'error': str(ex)}, status=400)
        e.save()
        return Response(entry_dict(e), status=status.HTTP_201_CREATED)


class DiaryDetailView(APIView):
    def delete(self, request, pk):
        DiaryEntry.objects.filter(pk=pk, user=request.user).delete()
        return Response(status=204)


class WeightListView(APIView):
    def get(self, request):
        return Response([weight_dict(w) for w in WeightEntry.objects.filter(user=request.user)])

    def post(self, request):
        d = request.data
        try:
            date = parse_date(d.get('date'))
            kg = number(d, 'weightKg', minimum=20)
        except ValueError as ex:
            return Response({'error': str(ex)}, status=400)
        w = WeightEntry.objects.create(user=request.user, date=date, weight_kg=kg, note=(d.get('note') or '')[:255])
        last = WeightEntry.objects.filter(user=request.user).order_by('-date', '-id').first()
        if last and last.id == w.id:  # самое свежее взвешивание = текущий вес в профиле
            p = get_profile(request.user)
            p.weight_kg = kg
            p.save()
        return Response(weight_dict(w), status=status.HTTP_201_CREATED)


class WeightDetailView(APIView):
    def delete(self, request, pk):
        WeightEntry.objects.filter(pk=pk, user=request.user).delete()
        return Response(status=204)
