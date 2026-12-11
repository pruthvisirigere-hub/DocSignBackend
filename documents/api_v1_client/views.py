from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import filters, generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from ..imports import UnsupportedFileType, extract_html_content, file_type_for
from ..models import documentsDocumentModel, documentsDocumentShareModel
from ..utils import can_edit, can_view, get_access_level
from .serializer import (
    documentsClientDocumentCreateSerializer,
    documentsClientDocumentDetailSerializer,
    documentsClientDocumentListSerializer,
    documentsClientDocumentShareSerializer,
    documentsClientDocumentShareUpdateSerializer,
)


class documentsClientDocumentCreateAPIView(generics.CreateAPIView):
    """Blank document, created by the logged-in user -- DRAFT/PRIVATE,
    owner forced to request.user (never client input)."""

    serializer_class = documentsClientDocumentCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(owner=request.user)
        out = documentsClientDocumentDetailSerializer(doc, context={"request": request})
        return Response(out.data, status=status.HTTP_201_CREATED)


class documentsClientDocumentListAPIView(generics.ListAPIView):
    """`?scope=` one of owned (default) / shared_with_me / shared_by_me /
    public. `owned` and `public` are mutually exclusive by construction
    (public excludes the caller's own docs, which already show under
    `owned`)."""

    serializer_class = documentsClientDocumentListSerializer
    filter_backends = (filters.SearchFilter,)
    search_fields = ("file_name",)

    def get_queryset(self):
        user = self.request.user
        scope = self.request.query_params.get("scope", "owned")

        if scope == "shared_with_me":
            qs = documentsDocumentModel.objects.filter(documentsDocumentShareModel_user_document__user=user)
        elif scope == "shared_by_me":
            qs = documentsDocumentModel.objects.filter(
                owner=user, documentsDocumentShareModel_user_document__isnull=False
            )
        elif scope == "public":
            qs = documentsDocumentModel.objects.filter(access_type="PUBLIC").exclude(owner=user)
        else:
            qs = documentsDocumentModel.objects.filter(owner=user)
        return qs.distinct().order_by("-date_updated")


class documentsClientDocumentDetailAPIView(APIView):
    """Retrieve / rename+edit-content / delete, keyed by slug.
    Not-found and no-access both read as 404 (don't leak existence of a
    private document to someone with no access at all); 403 is reserved
    for "I can see this exists but can't do that" (view-only trying to
    edit, non-owner trying to delete)."""

    def _get_object(self, slug):
        return get_object_or_404(documentsDocumentModel, slug=slug)

    def get(self, request, slug):
        doc = self._get_object(slug)
        if not can_view(doc, request.user):
            return Response("Document not found.", status=status.HTTP_404_NOT_FOUND)
        return Response(documentsClientDocumentDetailSerializer(doc, context={"request": request}).data)

    def patch(self, request, slug):
        doc = self._get_object(slug)
        access = get_access_level(doc, request.user)
        if access is None:
            return Response("Document not found.", status=status.HTTP_404_NOT_FOUND)
        if not can_edit(doc, request.user):
            return Response("You have view-only access to this document.", status=status.HTTP_403_FORBIDDEN)
        serializer = documentsClientDocumentDetailSerializer(
            doc, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, slug):
        doc = self._get_object(slug)
        access = get_access_level(doc, request.user)
        if access is None:
            return Response("Document not found.", status=status.HTTP_404_NOT_FOUND)
        if access != "owner":
            return Response("Only the owner can delete this document.", status=status.HTTP_403_FORBIDDEN)
        doc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class documentsClientDocumentUploadAPIView(APIView):
    """Upload a .txt/.md/.docx file -- creates a brand new document with
    its content converted to the same sanitized HTML the editor uses
    everywhere else. The original file is kept on `file` for re-download."""

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return Response("No file provided.", status=status.HTTP_400_BAD_REQUEST)
        if upload.size > settings.DOCUMENT_UPLOAD_MAX_BYTES:
            max_mb = settings.DOCUMENT_UPLOAD_MAX_BYTES // (1024 * 1024)
            return Response(f"File too large. Max {max_mb}MB.", status=status.HTTP_400_BAD_REQUEST)

        try:
            file_type = file_type_for(upload.name)
            content = extract_html_content(file_type, upload)
        except UnsupportedFileType as exc:
            return Response(str(exc), status=status.HTTP_400_BAD_REQUEST)

        doc = documentsDocumentModel.objects.create(
            owner=request.user,
            file_name=request.data.get("file_name") or upload.name.rsplit(".", 1)[0],
            file=upload,
            file_type=file_type,
            content=content,
        )
        out = documentsClientDocumentDetailSerializer(doc, context={"request": request})
        return Response(out.data, status=status.HTTP_201_CREATED)


class documentsClientDocumentShareAPIView(APIView):
    """Owner-only: list this document's shares, or share it with another
    registered user by email (idempotent -- sharing again just updates
    the access type)."""

    def _get_owned_document(self, request, slug):
        doc = get_object_or_404(documentsDocumentModel, slug=slug)
        return doc if doc.owner_id == request.user.id else None

    def get(self, request, slug):
        doc = self._get_owned_document(request, slug)
        if doc is None:
            return Response("Only the owner can view this document's shares.", status=status.HTTP_403_FORBIDDEN)
        shares = doc.documentsDocumentShareModel_user_document.all().order_by("-date_created")
        return Response(documentsClientDocumentShareSerializer(shares, many=True).data)

    def post(self, request, slug):
        doc = self._get_owned_document(request, slug)
        if doc is None:
            return Response("Only the owner can share this document.", status=status.HTTP_403_FORBIDDEN)
        serializer = documentsClientDocumentShareSerializer(data=request.data, context={"document": doc})
        serializer.is_valid(raise_exception=True)
        share = serializer.save()
        return Response(documentsClientDocumentShareSerializer(share).data, status=status.HTTP_201_CREATED)


class documentsClientDocumentShareDetailAPIView(APIView):
    """Owner-only: change a share's access level, or revoke it."""

    def _get_share_or_error(self, request, slug, share_slug):
        doc = get_object_or_404(documentsDocumentModel, slug=slug)
        if doc.owner_id != request.user.id:
            return None, Response(
                "Only the owner can manage this document's shares.", status=status.HTTP_403_FORBIDDEN
            )
        share = get_object_or_404(documentsDocumentShareModel, slug=share_slug, user_document=doc)
        return share, None

    def patch(self, request, slug, share_slug):
        share, error = self._get_share_or_error(request, slug, share_slug)
        if error:
            return error
        serializer = documentsClientDocumentShareUpdateSerializer(share, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(documentsClientDocumentShareSerializer(share).data)

    def delete(self, request, slug, share_slug):
        share, error = self._get_share_or_error(request, slug, share_slug)
        if error:
            return error
        share.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
