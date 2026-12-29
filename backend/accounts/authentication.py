from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CustomerProfile


def generate_customer_tokens(profile: CustomerProfile) -> dict[str, str]:
    refresh = RefreshToken()
    refresh['customer_id'] = str(profile.id)
    refresh['role'] = 'customer'
    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }


class CustomerJWTAuthentication(JWTAuthentication):
    """
    Authenticates CustomerProfile tokens carrying role='customer' and customer_id.
    Returns None for non-customer tokens so Admin JWTAuthentication can handle staff tokens.
    """

    def authenticate(self, request):
        header = self.get_header(request)
        if header is None:
            return None

        raw_token = self.get_raw_token(header)
        if raw_token is None:
            return None

        validated_token = self.get_validated_token(raw_token)
        if validated_token.get('role') != 'customer':
            return None

        customer_id = validated_token.get('customer_id')
        if not customer_id:
            raise AuthenticationFailed('Некорректный токен клиента.')

        try:
            profile = CustomerProfile.objects.get(id=customer_id)
        except CustomerProfile.DoesNotExist as exc:
            raise AuthenticationFailed('Профиль клиента не найден.') from exc

        return (profile, validated_token)
