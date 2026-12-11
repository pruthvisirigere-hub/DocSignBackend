from django.urls import path

from . import views

urlpatterns = [
    path(
        "auth/email-password-login",
        views.accountsAdminEmailPasswordLoginAPIView.as_view(),
        name="accountsAdminEmailPasswordLoginAPIViewURL",
    ),
    path(
        "auth/send-email-otp",
        views.accountsAdminSendEmailOTPAPIView.as_view(),
        name="accountsAdminSendEmailOTPAPIViewURL",
    ),
    path(
        "auth/verify-email-otp",
        views.accountsAdminVerifyEmailOTPAPIView.as_view(),
        name="accountsAdminVerifyEmailOTPAPIViewURL",
    ),
    path(
        "staff/create",
        views.accountsAdminCreateStaffAPIView.as_view(),
        name="accountsAdminCreateStaffAPIViewURL",
    ),
    path(
        "accounts/counts",
        views.accountsAdminAccountCountsAPIView.as_view(),
        name="accountsAdminAccountCountsAPIViewURL",
    ),
    path(
        "staff",
        views.accountsAdminStaffListAPIView.as_view(),
        name="accountsAdminStaffListAPIViewURL",
    ),
    path(
        "staff/<int:pk>",
        views.accountsAdminStaffDetailAPIView.as_view(),
        name="accountsAdminStaffDetailAPIViewURL",
    ),
    path(
        "customers",
        views.accountsAdminCustomerListAPIView.as_view(),
        name="accountsAdminCustomerListAPIViewURL",
    ),
    path(
        "customers/<int:pk>",
        views.accountsAdminCustomerDetailAPIView.as_view(),
        name="accountsAdminCustomerDetailAPIViewURL",
    ),
]
