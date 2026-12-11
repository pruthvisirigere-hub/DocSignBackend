"""App-level views that aren't admin/client specific (house standard §2) --
session management (refresh/logout), /me, and forgot/reset password are
genuinely shared by both customer and staff cookie sessions (both
authenticate by email/password)."""

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import clear_auth_cookies
from .models import accountsPasswordResetOTPModel, accountsUserModel
from .serializers import accountsMeModelSerializer


class accountsRefreshAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        raw = request.COOKIES.get(settings.SIMPLE_JWT["AUTH_COOKIE_REFRESH"])
        if not raw:
            return Response({"detail": "No refresh token."}, status=401)
        try:
            refresh = RefreshToken(raw)
            access = refresh.access_token
        except TokenError:
            return Response({"detail": "Invalid refresh token."}, status=401)
        response = Response({"detail": "Refreshed."})
        cfg = settings.SIMPLE_JWT
        response.set_cookie(
            cfg["AUTH_COOKIE"], str(access), httponly=True, samesite=cfg["AUTH_COOKIE_SAMESITE"],
            secure=cfg.get("AUTH_COOKIE_SECURE", False),
        )
        return response


class accountsLogoutAPIView(APIView):
    def post(self, request):
        return clear_auth_cookies(Response({"detail": "Logged out."}))


class accountsMeAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(accountsMeModelSerializer(request.user).data)

    def patch(self, request):
        serializer = accountsMeModelSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class accountsSetPasswordAPIView(APIView):
    """Lets an already-authenticated user (just verified by email OTP, or
    simply signed in) set/replace their password -- no old password
    required since the session itself already proves identity. This is
    what the storefront's post-OTP "set a password" step calls, and it
    doubles as a generic change-password action later."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        new_password = request.data.get("new_password") or ""
        if len(new_password) < 8:
            return Response({"detail": "Password must be at least 8 characters."}, status=400)
        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        return Response(accountsMeModelSerializer(request.user).data)


class accountsForgotPasswordAPIView(APIView):
    """Step 1 of forgot-password: issue an email OTP. Always replies with the
    same generic message so the endpoint can't be used to enumerate emails."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        if email and accountsUserModel.objects.filter(email=email).exists():
            otp = accountsPasswordResetOTPModel.issue(email)
            send_mail(
                subject="Your password reset code",
                message=f"Your password reset code is {otp.code}. It expires in 15 minutes.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
            )
        return Response({"detail": "If that email is registered, a reset code was sent."})


class accountsResetPasswordAPIView(APIView):
    """Step 2 of forgot-password: verify the OTP and set the new password."""

    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        code = request.data.get("code", "")
        new_password = request.data.get("new_password") or ""
        if len(new_password) < 8:
            return Response({"detail": "Password must be at least 8 characters."}, status=400)

        otp = (
            accountsPasswordResetOTPModel.objects.filter(email=email, consumed=False)
            .order_by("-date_created")
            .first()
        )
        if otp is None or otp.is_expired() or otp.attempts >= 5:
            return Response({"detail": "Reset code expired or not found."}, status=400)
        if otp.code != code:
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            return Response({"detail": "Incorrect code."}, status=400)

        user = accountsUserModel.objects.filter(email=email).first()
        if user is None:
            return Response({"detail": "Reset code expired or not found."}, status=400)

        otp.consumed = True
        otp.save(update_fields=["consumed"])
        user.set_password(new_password)
        user.save(update_fields=["password"])
        return Response({"detail": "Password reset. Log in with your new password."})
