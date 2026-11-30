from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from app.users.models import Profile


class ProfileTokenAuthentication(BaseAuthentication):
    """Authenticate a user's single, hashed profile API token."""

    keyword = b"bearer"

    def authenticate(self, request):
        auth = get_authorization_header(request).split()
        if not auth:
            return None

        if len(auth) != 2 or auth[0].lower() != self.keyword:
            raise AuthenticationFailed("Invalid authorization header.")

        try:
            token = auth[1].decode("ascii")
        except UnicodeDecodeError as exc:
            raise AuthenticationFailed("Invalid API token.") from exc

        token_hash = Profile.hash_api_token(token)
        profile = (
            Profile.objects.select_related("user")
            .filter(api_token_hash=token_hash)
            .first()
        )
        if profile is None:
            raise AuthenticationFailed("Invalid API token.")
        if not profile.user.is_active:
            raise AuthenticationFailed("This account is inactive.")

        return profile.user, None

    def authenticate_header(self, request):
        return "Bearer"
