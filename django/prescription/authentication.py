# store_app/authentication.py

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import Store, User  # ✅ दोनों models import करो

class StoreTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')

        if not auth_header:
            return None

        parts = auth_header.split()

        if len(parts) != 2 or parts[0].lower() != 'bearer':
            raise AuthenticationFailed('Authorization token must be provided as Bearer <token>.')

        token = parts[1]

        store = Store.objects.filter(token=token).first()

        if not store:
            return None

            # raise AuthenticationFailed('Invalid or expired token.')

        return (store, None)  # Django expects (user, auth)


class UserTokenAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')

        if not auth_header:
            return None

        parts = auth_header.split()

        if len(parts) != 2 or parts[0].lower() != 'bearer':
            raise AuthenticationFailed('Authorization token must be provided as Bearer <token>.')

        token = parts[1]

        user = User.objects.filter(token=token).first()

        if not user:
            return None
            # raise AuthenticationFailed('Invalid or expired token.')

        return (user, None)  # Django expects (user, auth)
