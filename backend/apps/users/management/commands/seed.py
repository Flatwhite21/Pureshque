import json
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.dateparse import parse_datetime

from apps.diary.models import DiaryEntry, WeightEntry
from apps.products.models import Product
from apps.products.catalog_data import IMG, PRODUCTS, RECIPES
from apps.recipes.calc import fill_totals, r1
from apps.recipes.models import Recipe, RecipeIngredient
from apps.users.models import Profile, User

# Тестовые учётные записи: id в seed.json -> (логин, email, пароль, телефон)
ACCOUNTS = {
    'user-1': ('user', 'user@pureshque.ru', 'user', '+79990000001'),
    'user-admin': ('admin', 'admin@pureshque.ru', 'admin', '+79990000002'),
}


class Command(BaseCommand):
    help = 'Заполняет БД демо-данными (пользователи, продукты, рецепты, дневник). Повторный запуск безопасен.'

    def handle(self, *args, **opts):
        if User.objects.exists():
            self.stdout.write('В базе уже есть пользователи — тестовые аккаунты не трогаем.')
            self.add_catalog()
            return
        data = json.load(open(settings.BASE_DIR / 'fixtures' / 'seed.json', encoding='utf-8'))
        users, products, recipes = {}, {}, {}
        for u in data['users']:
            username, email, password, phone = ACCOUNTS.get(u['id'], (u['email'], u['email'], None, None))  # без пароля = вход только через соцсеть
            user = User.objects.create_user(
                username=username, email=email, password=password, first_name=u['firstName'],
                last_name=u['lastName'], role=u['role'], provider=u['provider'], email_verified=True,
                phone=phone, phone_verified=bool(phone))
            User.objects.filter(pk=user.pk).update(date_joined=parse_datetime(u['dateJoined']))
            users[u['id']] = user
            pr = data['profiles'].get(u['id'])
            Profile.objects.create(user=user, **({
                'gender': pr['gender'], 'age': pr['age'], 'height_cm': pr['heightCm'], 'weight_kg': pr['weightKg'],
                'activity_level': pr['activityLevel'], 'goal': pr['goal'], 'daily_calorie_norm': pr['dailyCalorieNorm'],
                'daily_protein_norm': pr['dailyProteinNorm'], 'daily_fat_norm': pr['dailyFatNorm'],
                'daily_carb_norm': pr['dailyCarbNorm']} if pr else {}))
        for p in data['products']:
            products[p['id']] = Product.objects.create(
                name=p['name'], description=p.get('description', ''), category=p['category'],
                calories_per_100g=p['caloriesPer100g'], proteins_per_100g=p['proteinsPer100g'],
                fats_per_100g=p['fatsPer100g'], carbs_per_100g=p['carbsPer100g'], image=p.get('image', ''),
                is_global=p['isGlobal'], owner=users.get(p.get('ownerId')), source=p['source'])
        for r in data['recipes']:
            rec = Recipe.objects.create(
                title=r['title'], description=r['description'], author=users.get(r['authorId']), servings=r['servings'],
                total_weight_g=r['totalWeightG'], total_calories=r['totalCalories'], total_proteins=r['totalProteins'],
                total_fats=r['totalFats'], total_carbs=r['totalCarbs'], calories_per_100g=r['caloriesPer100g'],
                proteins_per_100g=r['proteinsPer100g'], fats_per_100g=r['fatsPer100g'], carbs_per_100g=r['carbsPer100g'],
                calories_per_serving=r['caloriesPerServing'], proteins_per_serving=r['proteinsPerServing'],
                fats_per_serving=r['fatsPerServing'], carbs_per_serving=r['carbsPerServing'], image=r.get('image', ''),
                cook_time_minutes=r.get('cookTimeMinutes'), instructions=r.get('instructions', []), is_public=r['isPublic'])
            recipes[r['id']] = rec
            for i in r['ingredients']:
                RecipeIngredient.objects.create(
                    recipe=rec, product=products.get(i['productId']), product_name=i['productName'], amount_g=i['amountG'],
                    calories=i['calories'], proteins=i['proteins'], fats=i['fats'], carbs=i['carbs'])
        for d in data['diary']:
            DiaryEntry.objects.create(
                user=users[d['userId']], date=d['date'], meal_type=d['mealType'], product=products.get(d.get('productId')),
                recipe=recipes.get(d.get('recipeId')), product_name=d['productName'], image=d.get('image', ''),
                amount_g=d.get('amountG'), servings=d.get('servings'), calories=d['calories'], proteins=d['proteins'],
                fats=d['fats'], carbs=d['carbs'])
        for w in data['weights']:
            WeightEntry.objects.create(user=users[w['userId']], date=w['date'], weight_kg=w['weightKg'], note=w.get('note', ''))
        self.add_catalog()
        self.stdout.write(self.style.SUCCESS('Готово. Вход: user / user (пользователь), admin / admin (администратор)'))

    def add_catalog(self):
        """Добавляет справочник продуктов и блюд. Уже существующие по названию пропускаются."""
        admin = User.objects.filter(role='admin').first()
        have = {n.lower() for n in Product.objects.filter(is_global=True).values_list('name', flat=True)}
        new_products = [
            Product(name=n, category=cat, calories_per_100g=k, proteins_per_100g=p, fats_per_100g=f,
                    carbs_per_100g=c, is_global=True, owner=admin, source='admin')
            for n, cat, k, p, f, c in PRODUCTS if n.lower() not in have]
        Product.objects.bulk_create(new_products)
        by_name = {p.name: p for p in Product.objects.filter(is_global=True)}
        have_recipes = set(Recipe.objects.values_list('title', flat=True))
        added = 0
        for title, desc, servings, minutes, img, items, steps in RECIPES:
            if title in have_recipes:
                continue
            rows, w, kcal, pr, fa, ca = [], 0.0, 0.0, 0.0, 0.0, 0.0
            for name, grams in items:
                prod, k = by_name[name], grams / 100
                row = RecipeIngredient(product=prod, product_name=prod.name, amount_g=grams,
                                       calories=r1(prod.calories_per_100g * k), proteins=r1(prod.proteins_per_100g * k),
                                       fats=r1(prod.fats_per_100g * k), carbs=r1(prod.carbs_per_100g * k))
                rows.append(row)
                w += grams; kcal += row.calories; pr += row.proteins; fa += row.fats; ca += row.carbs
            recipe = Recipe(title=title, description=desc, author=admin, image=IMG[img], is_public=True,
                            cook_time_minutes=minutes, instructions=steps)
            fill_totals(recipe, w, kcal, pr, fa, ca, servings)
            recipe.save()
            for row in rows:
                row.recipe = recipe
            RecipeIngredient.objects.bulk_create(rows)
            added += 1
        self.stdout.write(f'Каталог: добавлено продуктов — {len(new_products)}, блюд — {added}.')
