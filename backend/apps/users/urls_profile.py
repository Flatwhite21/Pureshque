from django.urls import path
from .views import NormView, ProfileView

urlpatterns = [
    path('', ProfileView.as_view()),
    path('norm/', NormView.as_view(), name='profile_norm'),
]
