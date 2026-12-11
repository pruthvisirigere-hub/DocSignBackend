import re

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils.crypto import get_random_string
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from ..authentication import set_auth_cookies
from ..models import accountsEmailOTPModel, accountsUserModel
from ..permissions import IsAdminOrSuperAdmin
from ..serializers import (
    accountsAdminStaffCreateSerializer,
    accountsAdminUserListSerializer,
    accountsMeModelSerializer,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class accountsAdminEmailPasswordLoginAPIView(APIView):
    """Admin console login: email + password for any staff account (admin
    and all other staff roles alike -- gated on is_staff, not a specific
    role). Mirrors accountsClientEmailPasswordLoginAPIView, filtered on
    is_staff instead of is_customer."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""

        user = accountsUserModel.objects.filter(email=email, is_staff=True).first()
        if user is None or not user.check_password(password):
            return Response({"detail": "Invalid email or password."}, status=400)

        response = Response(accountsMeModelSerializer(user).data, status=200)
        return set_auth_cookies(response, user)


class accountsAdminAccountCountsAPIView(APIView):
    """Counts backing the admin sidebar's Accounts card (customers vs
    staff)."""

    permission_classes = [IsAdminOrSuperAdmin]

    def get(self, request):
        return Response(
            {
                "customers": accountsUserModel.objects.filter(is_customer=True).count(),
                "staff": accountsUserModel.objects.filter(is_staff=True).count(),
            }
        )


class accountsAdminCreateStaffAPIView(APIView):
    """Single endpoint for creating any kind of staff account (superadmin,
    admin, fulfillment, support, finance, marketing -- house standard §4
    role booleans). No password is entered here: one is auto-generated and
    emailed to the new staff member's address."""

    permission_classes = [IsAdminOrSuperAdmin]

    @transaction.atomic
    def post(self, request):
        serializer = accountsAdminStaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        password = get_random_string(12)
        creator = getattr(accountsUserModel.objects, f"create_{data['role']}_user")
        user = creator(
            username=data["email"],
            password=password,
            email=data["email"],
            phone=data["phone"] or None,
            gender=data["gender"],
            date_of_birth=data["date_of_birth"],
        )

        # first_name/last_name are profile data, not auth data (see
        # accountsAdminUserListSerializer) -- the post_save signal on
        # accountsUserModel already created the profile row by now.
        profile = user.accountsUserProfileModel_user
        profile.first_name = data["first_name"]
        profile.last_name = data["last_name"]
        profile.save(update_fields=["first_name", "last_name"])

        send_mail(
            subject="Your staff account has been created",
            message=(
                f"An account has been created for you on the admin console.\n\n"
                f"Email: {data['email']}\n"
                f"Password: {password}\n\n"
                f"Please log in and change your password."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[data["email"]],
        )
        return Response(accountsMeModelSerializer(user).data, status=201)


class _accountsAdminUserListAPIView(generics.ListAPIView):
    """Shared table-data shape for the admin console's staff and customer
    list pages. Pagination, search and ordering all come from the project
    REST_FRAMEWORK defaults (LimitOffsetPagination)."""

    permission_classes = [IsAdminOrSuperAdmin]
    serializer_class = accountsAdminUserListSerializer
    filter_backends = (filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend)
    search_fields = ("email", "phone", "first_name", "last_name", "username")
    filterset_fields = ("status",)
    ordering_fields = ("date_joined", "last_login", "email", "first_name")
    ordering = ("-date_joined",)


class accountsAdminStaffListAPIView(_accountsAdminUserListAPIView):
    """Table data for the admin console's staff list -- every staff
    account regardless of role (role shown via `roles` on each row)."""

    queryset = accountsUserModel.objects.filter(is_staff=True)


class accountsAdminCustomerListAPIView(_accountsAdminUserListAPIView):
    """Table data for the admin console's customer list."""

    queryset = accountsUserModel.objects.filter(is_customer=True)


class _accountsAdminUserDetailAPIView(generics.RetrieveAPIView):
    """Single-record backer for each list view's row-level detail page
    (`/admin/accounts/<customers|staff>/<id>` on the frontend) -- same
    serializer as the list, since a detail page doesn't need any field
    the row didn't already carry."""

    permission_classes = [IsAdminOrSuperAdmin]
    serializer_class = accountsAdminUserListSerializer


class accountsAdminStaffDetailAPIView(_accountsAdminUserDetailAPIView):
    queryset = accountsUserModel.objects.filter(is_staff=True)


class accountsAdminCustomerDetailAPIView(_accountsAdminUserDetailAPIView):
    queryset = accountsUserModel.objects.filter(is_customer=True)


class accountsAdminSendEmailOTPAPIView(APIView):
    """Admin login, OTP step 1: issue an OTP for an existing staff account
    and email it for real. Mirrors accountsClientSendEmailOTPAPIView,
    filtered on is_staff instead of is_customer."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        if not EMAIL_RE.match(email):
            return Response({"detail": "Enter a valid email."}, status=400)

        if not accountsUserModel.objects.filter(email=email, is_staff=True).exists():
            return Response({"detail": "No user account found with this email."}, status=404)

        otp = accountsEmailOTPModel.issue(email)
        send_mail(
            subject="Your login code",
            message=f"Your login code is {otp.code}. It expires in 5 minutes.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
        return Response({"detail": "OTP sent."}, status=200)


class accountsAdminVerifyEmailOTPAPIView(APIView):
    """Admin login, OTP step 2: verify the OTP accountsAdminSendEmailOTPAPIView
    sent and log the staff member in. Mirrors
    accountsClientVerifyEmailOTPAPIView, filtered on is_staff instead of
    is_customer."""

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

        user = accountsUserModel.objects.filter(email=email, is_staff=True).first()
        if user is None:
            return Response({"detail": "No user account found with this email."}, status=404)

        response = Response(accountsMeModelSerializer(user).data, status=200)
        return set_auth_cookies(response, user)
