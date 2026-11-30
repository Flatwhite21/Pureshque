from django.urls import path
from .views import DiaryDetailView, DiaryListView

urlpatterns = [
    path('', DiaryListView.as_view(), name='diary_list'),
    path('<int:pk>/', DiaryDetailView.as_view()),
]
