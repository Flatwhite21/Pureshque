import datetime
from django.db.models import Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.diary.models import DiaryEntry, WeightEntry
from apps.users.views import get_profile


def day_totals(user, start=None, end=None):
    qs = DiaryEntry.objects.filter(user=user)
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    return list(qs.values('date').annotate(c=Sum('calories'), p=Sum('proteins'), f=Sum('fats'), u=Sum('carbs')).order_by('date'))


class AnalyticsSummaryView(APIView):
    """Средние / минимум / максимум за период + сравнение с нормой. ?from=&to="""
    def get(self, request):
        q = request.query_params
        start = datetime.date.fromisoformat(q['from']) if q.get('from') else None
        end = datetime.date.fromisoformat(q['to']) if q.get('to') else None
        days = day_totals(request.user, start, end)
        n = len(days)
        avg = lambda k: round(sum(d[k] for d in days) / n, 1) if n else 0
        prof = get_profile(request.user)
        return Response({
            'daysCount': n,
            'avgCalories': avg('c'), 'avgProteins': avg('p'), 'avgFats': avg('f'), 'avgCarbs': avg('u'),
            'minCalories': round(min((d['c'] for d in days), default=0)),
            'maxCalories': round(max((d['c'] for d in days), default=0)),
            'norm': {'calories': prof.daily_calorie_norm, 'proteins': prof.daily_protein_norm,
                     'fats': prof.daily_fat_norm, 'carbs': prof.daily_carb_norm},
            'byDay': [{'date': d['date'].isoformat(), 'calories': round(d['c']), 'proteins': round(d['p'], 1),
                       'fats': round(d['f'], 1), 'carbs': round(d['u'], 1)} for d in days],
        })


class RecommendationsView(APIView):
    """Рекомендации по питанию за день. ?date=ГГГГ-ММ-ДД (по умолчанию — сегодня)."""
    def get(self, request):
        date = request.query_params.get('date') or datetime.date.today().isoformat()
        prof = get_profile(request.user)
        t = day_totals(request.user, date, date)
        t = t[0] if t else dict(c=0, p=0, f=0, u=0)
        uid, recs = request.user.id, []

        def add(kind, severity, msg):
            recs.append({'id': f'{kind}-{date}', 'userId': str(uid), 'date': date, 'type': kind,
                         'severity': severity, 'message': msg, 'isRead': False})
        norm = prof.daily_calorie_norm
        if t['c'] == 0:
            add('calories', 'info', 'Сегодня в дневнике пока пусто — добавьте первый приём пищи.')
        elif t['c'] > norm * 1.1:
            add('calories', 'warning', f"Вы превысили норму калорий на {round(t['c'] - norm)} ккал.")
        elif t['c'] >= norm * 0.9:
            add('calories', 'success', 'Отлично! Калорийность дня близка к вашей норме.')
        if t['c'] and t['p'] < prof.daily_protein_norm * 0.8:
            add('protein', 'info', f"Белка пока {round(t['p'])} г из {round(prof.daily_protein_norm)} г — добавьте творог, рыбу или курицу.")
        if t['f'] > prof.daily_fat_norm * 1.2:
            add('fat', 'warning', 'Жиров сегодня больше нормы — выберите менее жирные продукты.')
        ws = list(WeightEntry.objects.filter(user=request.user).order_by('-date')[:2])
        if len(ws) == 2:
            diff = round(ws[0].weight_kg - ws[1].weight_kg, 1)
            if (prof.goal == 'lose' and diff < 0) or (prof.goal == 'gain' and diff > 0):
                add('weight', 'success', f'Вес меняется в нужную сторону ({diff:+} кг с прошлого взвешивания).')
            elif (prof.goal == 'lose' and diff > 0) or (prof.goal == 'gain' and diff < 0):
                add('weight', 'warning', f'Вес изменился на {diff:+} кг — против вашей цели.')
        return Response(recs)
