from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import accountsEmailOTPModel, accountsPasswordResetOTPModel

accountsUserModel = get_user_model()


class accountsClientAuthAPITests(TestCase):
    """Covers the customer-facing login surface: register, email/password
    login, email-OTP login, /me, and forgot/reset password."""

    def setUp(self):
        self.client = APIClient()
        self.email = "jane@example.com"
        self.password = "StrongPass123"

    def test_register_creates_customer_and_sets_auth_cookies(self):
        response = self.client.post(
            "/api/v1/auth/register",
            {"email": self.email, "password": self.password, "date_of_birth": "1990-05-01",
             "first_name": "Jane", "last_name": "Doe"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertTrue(accountsUserModel.objects.filter(email=self.email, is_customer=True).exists())
        self.assertIn("access_token", response.cookies)

    def test_register_rejects_short_password(self):
        response = self.client.post(
            "/api/v1/auth/register",
            {"email": self.email, "password": "short", "date_of_birth": "1990-05-01"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_verify_email_then_password_login(self):
        accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        response = self.client.post("/api/v1/auth/verify-email", {"email": self.email}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.post(
            "/api/v1/auth/email-password-login", {"email": self.email, "password": self.password}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn("access_token", response.cookies)

    def test_login_rejects_wrong_password(self):
        accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        response = self.client.post(
            "/api/v1/auth/email-password-login", {"email": self.email, "password": "wrong-password"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_email_otp_login_flow(self):
        accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        response = self.client.post("/api/v1/auth/send-email-otp", {"email": self.email}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        otp = accountsEmailOTPModel.objects.filter(email=self.email).latest("date_created")
        response = self.client.post(
            "/api/v1/auth/verify-email-otp", {"email": self.email, "code": otp.code}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertIn("access_token", response.cookies)

    def test_otp_login_rejects_wrong_code(self):
        accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        accountsEmailOTPModel.issue(self.email)
        response = self.client.post(
            "/api/v1/auth/verify-email-otp", {"email": self.email, "code": "000000"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_me_requires_auth_and_reflects_logged_in_user(self):
        response = self.client.get("/api/v1/me")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        user = accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        self.client.force_authenticate(user=user)
        response = self.client.get("/api/v1/me")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.email)

    def test_forgot_and_reset_password(self):
        user = accountsUserModel.objects.create_user(
            username=self.email, email=self.email, password=self.password, is_customer=True
        )
        response = self.client.post("/api/v1/auth/password/forgot", {"email": self.email}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        otp = accountsPasswordResetOTPModel.objects.filter(email=self.email).latest("date_created")
        response = self.client.post(
            "/api/v1/auth/password/reset",
            {"email": self.email, "code": otp.code, "new_password": "BrandNewPass123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        user.refresh_from_db()
        self.assertTrue(user.check_password("BrandNewPass123"))
