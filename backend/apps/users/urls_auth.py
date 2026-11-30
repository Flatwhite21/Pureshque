from django.urls import path
from .views import (ConfirmEmailView, LoginView, MeView, OAuthLoginView, OAuthUrlView,
                    PasswordResetConfirmView, PasswordResetRequestView, RegisterView)

urlpatterns = [
    path('register/', RegisterView.as_view()),
    path('login/', LoginView.as_view()),
    path('me/', MeView.as_view()),
    path('confirm/', ConfirmEmailView.as_view()),
    path('password-reset/', PasswordResetRequestView.as_view()),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view()),
    path('oauth/<str:provider>/url/', OAuthUrlView.as_view()),
    path('oauth/<str:provider>/', OAuthLoginView.as_view()),
]
