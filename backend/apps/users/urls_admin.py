from django.urls import path
from .views import AdminUserDetailView, AdminUsersView

urlpatterns = [
    path('users/', AdminUsersView.as_view()),
    path('users/<int:pk>/', AdminUserDetailView.as_view()),
]
