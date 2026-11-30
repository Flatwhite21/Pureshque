from django.urls import path
from .views import WeightDetailView, WeightListView

urlpatterns = [
    path('', WeightListView.as_view(), name='weight_list'),
    path('<int:pk>/', WeightDetailView.as_view()),
]
