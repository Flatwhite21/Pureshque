import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    c = APIClient()
    r = c.post('/api/auth/register/', {'email': 'a@test.ru', 'password': 'secret1', 'firstName': 'Аня'}, format='json')
    assert r.status_code == 201
    c.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])
    return c


def test_login_wrong_password():
    APIClient().post('/api/auth/register/', {'email': 'b@test.ru', 'password': 'secret1'}, format='json')
    r = APIClient().post('/api/auth/login/', {'email': 'b@test.ru', 'password': 'nope'}, format='json')
    assert r.status_code == 401


def test_login_by_username():
    from apps.users.models import User
    User.objects.create_user(username='user', email='user@pureshque.ru', password='user')
    r = APIClient().post('/api/auth/login/', {'email': 'user', 'password': 'user'}, format='json')
    assert r.status_code == 200 and r.data['access']


def test_requires_auth():
    assert APIClient().get('/api/products/').status_code == 401


def test_recipe_kbju_is_calculated_on_server(client):
    p1 = client.post('/api/products/', {'name': 'Курица', 'caloriesPer100g': 113, 'proteinsPer100g': 23.6,
                                        'fatsPer100g': 1.9, 'carbsPer100g': 0.4}, format='json').data
    p2 = client.post('/api/products/', {'name': 'Гречка', 'caloriesPer100g': 313, 'proteinsPer100g': 12.6,
                                        'fatsPer100g': 3.3, 'carbsPer100g': 62.1}, format='json').data
    r = client.post('/api/recipes/', {'title': 'Обед', 'servings': 2, 'ingredients': [
        {'productId': p1['id'], 'amountG': 170}, {'productId': p2['id'], 'amountG': 80}]}, format='json')
    assert r.status_code == 201
    assert r.data['totalWeightG'] == 250
    assert r.data['totalCalories'] == 442          # 192.1 + 250.4
    assert r.data['caloriesPerServing'] == 221


def test_diary_and_weight(client):
    r = client.post('/api/diary/', {'date': '2026-11-01', 'mealType': 'lunch', 'productName': 'Яблоко',
                                    'calories': 52, 'proteins': 0.3, 'fats': 0.2, 'carbs': 14}, format='json')
    assert r.status_code == 201
    assert len(client.get('/api/diary/?from=2026-11-01&to=2026-11-01').data) == 1
    assert client.post('/api/weight/', {'date': '2026-11-01', 'weightKg': 61.5}, format='json').status_code == 201
    assert client.get('/api/profile/').data['weightKg'] == 61.5


def test_admin_endpoints_forbidden_for_user(client):
    assert client.get('/api/admin/users/').status_code == 403
    assert client.get('/api/admin/backups/').status_code == 403
