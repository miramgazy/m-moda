from django.urls import path

from .views import AdminPrintAgentsListView, MyOrdersListView, OrderCreateView

urlpatterns = [
    path('orders/', OrderCreateView.as_view(), name='order-create'),
    path('orders/my/', MyOrdersListView.as_view(), name='orders-my'),
    path('admin/print-agents/', AdminPrintAgentsListView.as_view(), name='admin-print-agents'),
]
