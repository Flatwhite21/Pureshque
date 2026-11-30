from django.urls import path
from .views import ExternalProductSearchView, ProductDetailView, ProductImageView, ProductListView

urlpatterns = [
    path('', ProductListView.as_view(), name='product_list'),
    path('external/', ExternalProductSearchView.as_view()),
    path('<int:pk>/', ProductDetailView.as_view()),
    path('<int:pk>/image/', ProductImageView.as_view()),
]
