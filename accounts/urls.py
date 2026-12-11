from django.urls import include, path

from . import views

urlpatterns = [
    path("auth/refresh", views.accountsRefreshAPIView.as_view(), name="accountsRefreshAPIViewURL"),
    path("auth/logout", views.accountsLogoutAPIView.as_view(), name="accountsLogoutAPIViewURL"),
    path(
        "auth/password/set",
        views.accountsSetPasswordAPIView.as_view(),
        name="accountsSetPasswordAPIViewURL",
    ),
    path(
        "auth/password/forgot",
        views.accountsForgotPasswordAPIView.as_view(),
        name="accountsForgotPasswordAPIViewURL",
    ),
    path(
        "auth/password/reset",
        views.accountsResetPasswordAPIView.as_view(),
        name="accountsResetPasswordAPIViewURL",
    ),
    path("me", views.accountsMeAPIView.as_view(), name="accountsMeAPIViewURL"),
    path("", include("accounts.api_v1_client.urls")),
]

admin_urlpatterns = [
    path("", include("accounts.api_v1_admin.urls")),
]
