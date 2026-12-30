from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.authentication import CustomerJWTAuthentication
from accounts.permissions import IsAuthenticatedCustomer, IsOnboardedCustomer, IsSuperUser

from .models import Order, PrintAgent
from .serializers import CreateOrderSerializer, OrderSerializer, PrintAgentSerializer
from .services import create_order_atomic


class OrderCreateView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsOnboardedCustomer]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_order_atomic(request.user, serializer.validated_data)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class MyOrdersListView(APIView):
    authentication_classes = [CustomerJWTAuthentication]
    permission_classes = [IsAuthenticatedCustomer]

    def get(self, request):
        orders = (
            Order.objects.filter(customer=request.user)
            .prefetch_related('items')
            .order_by('-created_at')
        )
        return Response(OrderSerializer(orders, many=True).data)


class AdminPrintAgentsListView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAdminUser, IsSuperUser]

    def get(self, request):
        agents = PrintAgent.objects.all().order_by('-last_heartbeat_at', 'name')
        return Response(PrintAgentSerializer(agents, many=True).data)
