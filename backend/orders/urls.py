from django.urls import path

from .scanner_views import (
    ScannerAssignTrackingView,
    ScannerAuthView,
    ScannerOrderLookupView,
)
from .views import (
    AdminOrdersListView,
    AdminOrderStatusUpdateView,
    AdminPrintAgentsListView,
    MyOrdersListView,
    OrderCreateView,
)

urlpatterns = [
    path('orders/', OrderCreateView.as_view(), name='order-create'),
    path('orders/my/', MyOrdersListView.as_view(), name='orders-my'),
    path('admin/orders/', AdminOrdersListView.as_view(), name='admin-orders-list'),
    path('admin/orders/<uuid:pk>/status/', AdminOrderStatusUpdateView.as_view(), name='admin-order-status'),
    path('admin/print-agents/', AdminPrintAgentsListView.as_view(), name='admin-print-agents'),
    path('scanner/auth/', ScannerAuthView.as_view(), name='scanner-auth'),
    path('scanner/order/', ScannerOrderLookupView.as_view(), name='scanner-order-lookup-query'),
    path('scanner/order/tracking/', ScannerAssignTrackingView.as_view(), name='scanner-assign-tracking-body'),
    path('scanner/orders/<str:order_number>/', ScannerOrderLookupView.as_view(), name='scanner-order-lookup'),
    path(
        'scanner/orders/<str:order_number>/tracking/',
        ScannerAssignTrackingView.as_view(),
        name='scanner-assign-tracking',
    ),
]
