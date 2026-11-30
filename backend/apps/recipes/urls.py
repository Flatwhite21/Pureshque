from django.urls import path
from .views import RecipeDetailView, RecipeImageView, RecipeListView

urlpatterns = [
    path('', RecipeListView.as_view(), name='recipe_list'),
    path('<int:pk>/', RecipeDetailView.as_view()),
    path('<int:pk>/image/', RecipeImageView.as_view()),
]
