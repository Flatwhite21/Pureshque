from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common import is_admin, iso, save_image, sid, to_int
from apps.products.models import Product
from .models import Recipe, RecipeIngredient


def recipe_dict(r):
    return {
        'id': sid(r.id), 'title': r.title, 'description': r.description,
        'authorId': sid(r.author_id), 'authorName': r.author.first_name if r.author else 'Pureshque',
        'servings': r.servings, 'totalWeightG': r.total_weight_g, 'totalCalories': r.total_calories,
        'totalProteins': r.total_proteins, 'totalFats': r.total_fats, 'totalCarbs': r.total_carbs,
        'caloriesPer100g': r.calories_per_100g, 'proteinsPer100g': r.proteins_per_100g,
        'fatsPer100g': r.fats_per_100g, 'carbsPer100g': r.carbs_per_100g,
        'caloriesPerServing': r.calories_per_serving, 'proteinsPerServing': r.proteins_per_serving,
        'fatsPerServing': r.fats_per_serving, 'carbsPerServing': r.carbs_per_serving,
        'ingredients': [{
            'id': sid(i.id), 'productId': sid(i.product_id), 'productName': i.product_name,
            'amountG': i.amount_g, 'calories': i.calories, 'proteins': i.proteins, 'fats': i.fats, 'carbs': i.carbs,
        } for i in r.ingredients.all()],
        'image': r.image or None, 'isPublic': r.is_public, 'cookTimeMinutes': r.cook_time_minutes,
        'instructions': r.instructions or [], 'createdAt': iso(r.created_at), 'updatedAt': iso(r.updated_at),
    }


def visible_recipes(user):
    qs = Recipe.objects.select_related('author').prefetch_related('ingredients')
    return qs if is_admin(user) else qs.filter(Q(is_public=True) | Q(author=user))


def r1(x):
    return round(x, 1)


@transaction.atomic
def save_recipe(request, recipe=None):
    """Создание / редактирование. КБЖУ пересчитывается на сервере по данным продуктов."""
    d = request.data
    title = (d.get('title') or '').strip()
    items = d.get('ingredients') or []
    if not title or not items:
        raise ValueError('Укажите название и добавьте хотя бы один ингредиент')
    ids = [to_int(i.get('productId')) for i in items]
    products = {p.id: p for p in Product.objects.filter(id__in=[x for x in ids if x])}
    rows, tot = [], dict(w=0.0, c=0.0, p=0.0, f=0.0, u=0.0)
    for item, pid in zip(items, ids):
        prod = products.get(pid)
        grams = float(item.get('amountG') or 0)
        if not prod or grams <= 0:
            raise ValueError('Некорректный ингредиент (продукт не найден или вес ≤ 0)')
        k = grams / 100
        row = RecipeIngredient(product=prod, product_name=prod.name, amount_g=grams,
                               calories=r1(prod.calories_per_100g * k), proteins=r1(prod.proteins_per_100g * k),
                               fats=r1(prod.fats_per_100g * k), carbs=r1(prod.carbs_per_100g * k))
        rows.append(row)
        tot['w'] += grams; tot['c'] += row.calories; tot['p'] += row.proteins; tot['f'] += row.fats; tot['u'] += row.carbs
    servings = max(1, int(float(d.get('servings') or 1)))
    k100 = 100 / tot['w']
    if recipe is None:
        recipe = Recipe(author=request.user)
    recipe.title, recipe.description = title, (d.get('description') or '').strip()
    recipe.servings, recipe.is_public = servings, bool(d.get('isPublic', True))
    recipe.cook_time_minutes = to_int(d.get('cookTimeMinutes'))
    if isinstance(d.get('instructions'), list):
        recipe.instructions = d['instructions']
    if d.get('image') and not recipe.image:
        recipe.image = d['image']
    recipe.total_weight_g, recipe.total_calories = round(tot['w']), round(tot['c'])
    recipe.total_proteins, recipe.total_fats, recipe.total_carbs = r1(tot['p']), r1(tot['f']), r1(tot['u'])
    recipe.calories_per_100g, recipe.proteins_per_100g = round(tot['c'] * k100), r1(tot['p'] * k100)
    recipe.fats_per_100g, recipe.carbs_per_100g = r1(tot['f'] * k100), r1(tot['u'] * k100)
    recipe.calories_per_serving, recipe.proteins_per_serving = round(tot['c'] / servings), r1(tot['p'] / servings)
    recipe.fats_per_serving, recipe.carbs_per_serving = r1(tot['f'] / servings), r1(tot['u'] / servings)
    recipe.save()
    recipe.ingredients.all().delete()
    for row in rows:
        row.recipe = recipe
    RecipeIngredient.objects.bulk_create(rows)
    return Recipe.objects.select_related('author').prefetch_related('ingredients').get(pk=recipe.pk)


class RecipeListView(APIView):
    def get(self, request):
        qs = visible_recipes(request.user)
        q = request.query_params.get('q')
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
        return Response([recipe_dict(r) for r in qs.order_by('-created_at')])

    def post(self, request):
        try:
            return Response(recipe_dict(save_recipe(request)), status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)


class RecipeDetailView(APIView):
    def _get(self, request, pk):
        r = Recipe.objects.filter(pk=pk).first()
        if not r:
            return None, Response({'error': 'Рецепт не найден'}, status=404)
        if not (is_admin(request.user) or r.author_id == request.user.id):
            return None, Response({'error': 'Нет прав на изменение этого рецепта'}, status=403)
        return r, None

    def put(self, request, pk):
        r, bad = self._get(request, pk)
        if bad:
            return bad
        try:
            return Response(recipe_dict(save_recipe(request, r)))
        except ValueError as e:
            return Response({'error': str(e)}, status=400)

    def delete(self, request, pk):
        r, bad = self._get(request, pk)
        if bad:
            return bad
        r.delete()
        return Response(status=204)


class RecipeImageView(RecipeDetailView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        r, bad = self._get(request, pk)
        if bad:
            return bad
        try:
            r.image = save_image(request.FILES.get('image'))
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
        r.save()
        return Response(recipe_dict(Recipe.objects.select_related('author').prefetch_related('ingredients').get(pk=r.pk)))

    def delete(self, request, pk):
        r, bad = self._get(request, pk)
        if bad:
            return bad
        r.image = ''
        r.save()
        return Response(recipe_dict(Recipe.objects.select_related('author').prefetch_related('ingredients').get(pk=r.pk)))
