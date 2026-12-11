import re

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from ..authentication import set_auth_cookies
from ..models import accountsAddressModel, accountsEmailOTPModel, accountsUserFitDetailsModel, accountsUserModel
from ..serializers import accountsAddressSerializer, accountsMeModelSerializer, accountsUserFitDetailsSerializer

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class accountsClientVerifyEmailAPIView(APIView):
    """Customer login entry point: submit an email and get back whether a
    customer account exists for it. No OTP is issued here -- that's a
    separate step once this confirms the account exists."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        if not EMAIL_RE.match(email):
            return Response({"detail": "Enter a valid email."}, status=400)

        if not accountsUserModel.objects.filter(email=email, is_customer=True).exists():
            return Response({"detail": "No user account found with this email."}, status=404)

        return Response({"detail": "Account found."}, status=200)


class accountsClientEmailPasswordLoginAPIView(APIView):
    """Verifies email + password and logs the customer in."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""

        user = accountsUserModel.objects.filter(email=email, is_customer=True).first()
        if user is None or not user.check_password(password):
            return Response({"detail": "Invalid email or password."}, status=400)

        response = Response(accountsMeModelSerializer(user).data, status=200)
        return set_auth_cookies(response, user)


class accountsClientSendEmailOTPAPIView(APIView):
    """Login step 2: issue an OTP for an existing customer account and
    email it for real (django.core.mail.send_mail, house EMAIL_* settings).
    404s the same way accountsClientVerifyEmailAPIView does if there's no
    account -- call that first to decide which screen to show."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        if not EMAIL_RE.match(email):
            return Response({"detail": "Enter a valid email."}, status=400)

        if not accountsUserModel.objects.filter(email=email, is_customer=True).exists():
            return Response({"detail": "No user account found with this email."}, status=404)

        otp = accountsEmailOTPModel.issue(email)
        send_mail(
            subject="Your login code",
            message=f"Your login code is {otp.code}. It expires in 5 minutes.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
        return Response({"detail": "OTP sent."}, status=200)


class accountsClientVerifyEmailOTPAPIView(APIView):
    """Login step 3: verify the OTP accountsClientSendEmailOTPAPIView sent
    and log the customer in."""

    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        code = request.data.get("code", "")

        otp = (
            accountsEmailOTPModel.objects.filter(email=email, consumed=False)
            .order_by("-date_created")
            .first()
        )
        if otp is None or otp.is_expired() or otp.attempts >= 5:
            return Response({"detail": "OTP expired or not found."}, status=400)
        if otp.code != code:
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            return Response({"detail": "Incorrect code."}, status=400)

        otp.consumed = True
        otp.save(update_fields=["consumed"])

        user = accountsUserModel.objects.filter(email=email, is_customer=True).first()
        if user is None:
            return Response({"detail": "No user account found with this email."}, status=404)

        response = Response(accountsMeModelSerializer(user).data, status=200)
        return set_auth_cookies(response, user)


class accountsClientRegisterAPIView(APIView):
    """Customer signup: email + password + date_of_birth mandatory,
    first_name/last_name optional -- stored on the profile, not the user."""

    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        date_of_birth_raw = request.data.get("date_of_birth") or ""

        if not EMAIL_RE.match(email):
            return Response({"detail": "Enter a valid email."}, status=400)
        if len(password) < 8:
            return Response({"detail": "Password must be at least 8 characters."}, status=400)
        date_of_birth = parse_date(date_of_birth_raw) if isinstance(date_of_birth_raw, str) else None
        if not date_of_birth:
            return Response({"detail": "date_of_birth must be a valid date (YYYY-MM-DD)."}, status=400)
        if accountsUserModel.objects.filter(email=email).exists():
            return Response({"detail": "An account with this email already exists."}, status=400)

        user = accountsUserModel.objects.create_user(
            username=email,
            email=email,
            password=password,
            date_of_birth=date_of_birth,
            is_customer=True,
        )

        profile = user.accountsUserProfileModel_user
        profile.first_name = request.data.get("first_name", "")
        profile.last_name = request.data.get("last_name", "")
        profile.save(update_fields=["first_name", "last_name"])

        response = Response(accountsMeModelSerializer(user).data, status=201)
        return set_auth_cookies(response, user)


class accountsClientFitDetailsAPIView(APIView):
    """The signed-in customer's own body measurements and fit preferences
    (account page "fit details" card) -- one row per customer, created on
    first save via get_or_create since accountsUserFitDetailsModel isn't
    provisioned by the post_save signal like the profile is."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        fit_details, _ = accountsUserFitDetailsModel.objects.get_or_create(user=request.user)
        return Response(accountsUserFitDetailsSerializer(fit_details).data)

    def patch(self, request):
        fit_details, _ = accountsUserFitDetailsModel.objects.get_or_create(user=request.user)
        serializer = accountsUserFitDetailsSerializer(fit_details, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class accountsClientAddressListCreateAPIView(APIView):
    """The signed-in customer's own saved addresses (account page +
    checkout) -- list and create. Default addresses are unique per
    customer, not globally, so setting one unsets any other default this
    same customer already had."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        addresses = accountsAddressModel.objects.filter(customer=request.user).order_by("-is_default", "-date_created")
        return Response(accountsAddressSerializer(addresses, many=True).data)

    @transaction.atomic
    def post(self, request):
        serializer = accountsAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_default"):
            accountsAddressModel.objects.filter(customer=request.user, is_default=True).update(is_default=False)
        address = serializer.save(customer=request.user)
        return Response(accountsAddressSerializer(address).data, status=201)


class accountsClientAddressDetailAPIView(APIView):
    """Update or remove one of the signed-in customer's own addresses --
    scoped to request.user so one customer can never touch another's."""

    permission_classes = [permissions.IsAuthenticated]

    def _get_object(self, request, pk):
        return get_object_or_404(accountsAddressModel, pk=pk, customer=request.user)

    @transaction.atomic
    def patch(self, request, pk):
        address = self._get_object(request, pk)
        serializer = accountsAddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("is_default"):
            accountsAddressModel.objects.filter(customer=request.user, is_default=True).exclude(pk=pk).update(
                is_default=False
            )
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        address = self._get_object(request, pk)
        address.delete()
        return Response(status=204)
