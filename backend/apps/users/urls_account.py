from django.urls import path
from .views import (AccountPhoneView, AccountView, AvatarView, ChangePasswordView, ResendConfirmationView)

urlpatterns = [
    path('', AccountView.as_view()),
    path('password/', ChangePasswordView.as_view()),
    path('phone/', AccountPhoneView.as_view()),
    path('avatar/', AvatarView.as_view()),
    path('resend-confirmation/', ResendConfirmationView.as_view()),
]
