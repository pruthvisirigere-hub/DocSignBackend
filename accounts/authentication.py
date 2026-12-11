from django.conf import settings
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken


class accountsCookieJWTAuthentication(JWTAuthentication):
    """Reads the access token from the httpOnly cookie set by /auth/* views,
    falling back to the Authorization header (useful for API tooling/tests)."""

    def authenticate(self, request):
        header_result = super().authenticate(request)
        if header_result is not None:
            return header_result
        raw_token = request.COOKIES.get(settings.SIMPLE_JWT["AUTH_COOKIE"])
        if raw_token is None:
            return None
        try:
            validated_token = self.get_validated_token(raw_token)
            return self.get_user(validated_token), validated_token
        except (TokenError, AuthenticationFailed):
            # A stale/invalid cookie (expired, signature mismatch, or
            # pointing at a since-deleted user) must not take down every
            # endpoint that reads it -- DRF runs authentication before
            # permission_classes, so an uncaught failure here 401s even
            # AllowAny views. Treat it as "no credentials" instead: an
            # IsAuthenticated view still correctly 401s via its permission
            # check, just with a clean "not authenticated" rather than this.
            return None


def set_auth_cookies(response, user):
    refresh = RefreshToken.for_user(user)
    access = refresh.access_token
    cfg = settings.SIMPLE_JWT
    response.set_cookie(
        cfg["AUTH_COOKIE"], str(access), httponly=cfg["AUTH_COOKIE_HTTP_ONLY"],
        samesite=cfg["AUTH_COOKIE_SAMESITE"], secure=cfg.get("AUTH_COOKIE_SECURE", False),
        max_age=int(cfg["ACCESS_TOKEN_LIFETIME"].total_seconds()),
    )
    response.set_cookie(
        cfg["AUTH_COOKIE_REFRESH"], str(refresh), httponly=cfg["AUTH_COOKIE_HTTP_ONLY"],
        samesite=cfg["AUTH_COOKIE_SAMESITE"], secure=cfg.get("AUTH_COOKIE_SECURE", False),
        max_age=int(cfg["REFRESH_TOKEN_LIFETIME"].total_seconds()),
    )
    return response


def clear_auth_cookies(response):
    cfg = settings.SIMPLE_JWT
    response.delete_cookie(cfg["AUTH_COOKIE"])
    response.delete_cookie(cfg["AUTH_COOKIE_REFRESH"])
    return response
