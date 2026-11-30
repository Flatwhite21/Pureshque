import json
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.dateparse import parse_datetime

from apps.diary.models import DiaryEntry, WeightEntry
from apps.products.models import Product
from apps.recipes.models import Recipe, RecipeIngredient
from apps.users.models import Profile, User

# Тестовые учётные записи: id в seed.json -> (логин, email, пароль)
ACCOUNTS = {
    'user-1': ('user', 'user@pureshque.ru', 'user'),
    'user-admin': ('admin', 'admin@pureshque.ru', 'admin'),
}


class Command(BaseCommand):
    help = 'Заполняет БД демо-данными (пользователи, продукты, рецепты, дневник). Повторный запуск безопасен.'

    def handle(self, *args, **opts):
        if User.objects.exists():
            self.stdout.write('В базе уже есть пользователи — seed пропущен.')
            return
        data = json.load(open(settings.BASE_DIR / 'fixtures' / 'seed.json', encoding='utf-8'))
        users, products, recipes = {}, {}, {}
        for u in data['users']:
            username, email, password = ACCOUNTS.get(u['id'], (u['email'], u['email'], None))  # без пароля = вход только через соцсеть
            user = User.objects.create_user(
                username=username, email=email, password=password, first_name=u['firstName'],
                last_name=u['lastName'], role=u['role'], provider=u['provider'], email_verified=True)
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
        self.stdout.write(self.style.SUCCESS('Готово. Вход: user / user (пользователь), admin / admin (администратор)'))
