from django.urls import path

from . import views

urlpatterns = [
    path(
        "auth/verify-email",
        views.accountsClientVerifyEmailAPIView.as_view(),
        name="accountsClientVerifyEmailAPIViewURL",
    ),
    path(
        "auth/email-password-login",
        views.accountsClientEmailPasswordLoginAPIView.as_view(),
        name="accountsClientEmailPasswordLoginAPIViewURL",
    ),
    path(
        "auth/send-email-otp",
        views.accountsClientSendEmailOTPAPIView.as_view(),
        name="accountsClientSendEmailOTPAPIViewURL",
    ),
    path(
        "auth/verify-email-otp",
        views.accountsClientVerifyEmailOTPAPIView.as_view(),
        name="accountsClientVerifyEmailOTPAPIViewURL",
    ),
    path(
        "auth/register",
        views.accountsClientRegisterAPIView.as_view(),
        name="accountsClientRegisterAPIViewURL",
    ),
    path(
        "fit-details",
        views.accountsClientFitDetailsAPIView.as_view(),
        name="accountsClientFitDetailsAPIViewURL",
    ),
    path(
        "addresses",
        views.accountsClientAddressListCreateAPIView.as_view(),
        name="accountsClientAddressListCreateAPIViewURL",
    ),
    path(
        "addresses/<int:pk>",
        views.accountsClientAddressDetailAPIView.as_view(),
        name="accountsClientAddressDetailAPIViewURL",
    ),
]
