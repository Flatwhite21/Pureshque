import pytest

from apps.users.models import Profile, User

pytestmark = pytest.mark.django_db


def make_profile(**kwargs):
    user = User.objects.create_user(username='t', email='t@test.ru', password='secret1')
    return Profile.objects.create(user=user, **kwargs)


def test_mifflin_norm_for_weight_loss():
    # Женщина, 26 лет, 62 кг, 168 см, средняя активность, цель — снижение веса
    p = make_profile(gender='female', age=26, height_cm=168, weight_kg=62, activity_level='medium', goal='lose')
    calories, proteins, fats, carbs = p.calculate_mifflin_st_jeor()
    assert calories == 1710          # BMR 1379 * 1.55 = 2137, минус 20%
    assert proteins == 124           # 2.0 г/кг
    assert fats == 56                # 0.9 г/кг
    assert carbs == max(0, round((1710 - 124 * 4 - 56 * 9) / 4))


def test_mifflin_norm_for_gain_is_higher():
    p = make_profile(gender='male', age=30, height_cm=180, weight_kg=80, activity_level='high', goal='gain')
    gain = p.calculate_mifflin_st_jeor()[0]
    p.goal = 'maintain'
    assert gain > p.calculate_mifflin_st_jeor()[0]
