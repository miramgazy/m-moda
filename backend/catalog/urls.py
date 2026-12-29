from django.urls import path

from .views import (
    AdminStoreSettingsView,
    CategoryListView,
    DeliveryCalculateView,
    DeliverySettingsListView,
    ProductDetailView,
    ProductListView,
    PublicStoreSettingsView,
)

urlpatterns = [
    path('catalog/categories/', CategoryListView.as_view(), name='catalog-categories'),
    path('catalog/products/', ProductListView.as_view(), name='catalog-products'),
    path('catalog/products/<uuid:pk>/', ProductDetailView.as_view(), name='catalog-product-detail'),
    path('delivery/settings/', DeliverySettingsListView.as_view(), name='delivery-settings'),
    path('delivery/calculate/', DeliveryCalculateView.as_view(), name='delivery-calculate'),
    path('store/settings/', PublicStoreSettingsView.as_view(), name='public-store-settings'),
    path('admin/store/settings/', AdminStoreSettingsView.as_view(), name='admin-store-settings'),
]
