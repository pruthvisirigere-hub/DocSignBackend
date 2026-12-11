from django.urls import include, path

urlpatterns = [
    path("api/client/v1/", include("documents.api_v1_client.urls")),
]
