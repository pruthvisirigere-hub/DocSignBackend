from django.urls import path

from . import views

urlpatterns = [
    path(
        "documents",
        views.documentsClientDocumentListAPIView.as_view(),
        name="documentsClientDocumentListAPIViewURL",
    ),
    path(
        "documents/create",
        views.documentsClientDocumentCreateAPIView.as_view(),
        name="documentsClientDocumentCreateAPIViewURL",
    ),
    path(
        "documents/upload",
        views.documentsClientDocumentUploadAPIView.as_view(),
        name="documentsClientDocumentUploadAPIViewURL",
    ),
    path(
        "documents/<slug:slug>",
        views.documentsClientDocumentDetailAPIView.as_view(),
        name="documentsClientDocumentDetailAPIViewURL",
    ),
    path(
        "documents/<slug:slug>/share",
        views.documentsClientDocumentShareAPIView.as_view(),
        name="documentsClientDocumentShareAPIViewURL",
    ),
    path(
        "documents/<slug:slug>/share/<slug:share_slug>",
        views.documentsClientDocumentShareDetailAPIView.as_view(),
        name="documentsClientDocumentShareDetailAPIViewURL",
    ),
]
