from django.urls import path
from .views import RecipesXlsxView

urlpatterns = [
    path('recipes/', RecipesXlsxView.as_view()),
]
