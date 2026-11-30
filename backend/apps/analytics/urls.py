from django.urls import path
from .views import AnalyticsSummaryView, RecommendationsView

urlpatterns = [
    path('summary/', AnalyticsSummaryView.as_view(), name='analytics_summary'),
    path('recommendations/', RecommendationsView.as_view()),
]
