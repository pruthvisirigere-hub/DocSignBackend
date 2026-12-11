import io

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from docx import Document as DocxDocument
from rest_framework import status
from rest_framework.test import APITestCase

from .imports import extract_html_content, file_type_for, sanitize_html
from .models import documentsDocumentModel, documentsDocumentShareModel
from .utils import get_access_level

accountsUserModel = get_user_model()


class FileTypeDetectionTests(TestCase):
    def test_rejects_unsupported_extension(self):
        with self.assertRaises(Exception):
            file_type_for("resume.pdf")

    def test_accepts_txt_md_docx(self):
        self.assertEqual(file_type_for("notes.txt"), "TXT")
        self.assertEqual(file_type_for("notes.MD"), "MD")
        self.assertEqual(file_type_for("notes.docx"), "DOCX")


class SanitizationTests(TestCase):
    def test_strips_disallowed_tags(self):
        html = sanitize_html("<p>hello</p><script>alert(1)</script>")
        self.assertIn("<p>hello</p>", html)
        self.assertNotIn("<script>", html)

    def test_keeps_allowed_formatting_tags(self):
        html = sanitize_html("<h1>Title</h1><p><strong>bold</strong> <em>i</em> <u>u</u></p>")
        self.assertIn("<h1>Title</h1>", html)
        self.assertIn("<strong>bold</strong>", html)


class DocxConversionTests(TestCase):
    def _build_docx(self):
        doc = DocxDocument()
        doc.add_heading("My Title", level=1)
        p = doc.add_paragraph()
        run = p.add_run("bold text")
        run.bold = True
        doc.add_paragraph("bullet one", style="List Bullet")
        doc.add_paragraph("bullet two", style="List Bullet")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        return SimpleUploadedFile("sample.docx", buf.read())

    def test_heading_bold_and_list_survive_conversion(self):
        html = extract_html_content("DOCX", self._build_docx())
        self.assertIn("<h1>My Title</h1>", html)
        self.assertIn("<strong>bold text</strong>", html)
        self.assertIn("<ul>", html)
        self.assertEqual(html.count("<li>"), 2)


class AccessLevelTests(TestCase):
    def setUp(self):
        self.owner = accountsUserModel.objects.create_user(username="owner", email="owner@x.com", password="x")
        self.other = accountsUserModel.objects.create_user(username="other", email="other@x.com", password="x")
        self.stranger = accountsUserModel.objects.create_user(
            username="stranger", email="stranger@x.com", password="x"
        )
        self.doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")

    def test_owner_has_owner_access(self):
        self.assertEqual(get_access_level(self.doc, self.owner), "owner")

    def test_stranger_has_no_access_on_private_doc(self):
        self.assertIsNone(get_access_level(self.doc, self.stranger))

    def test_shared_user_gets_their_share_type(self):
        documentsDocumentShareModel.objects.create(user_document=self.doc, user=self.other, type="EDIT")
        self.assertEqual(get_access_level(self.doc, self.other), "edit")

    def test_public_doc_is_viewable_by_any_authenticated_user(self):
        self.doc.access_type = "PUBLIC"
        self.doc.save(update_fields=["access_type"])
        self.assertEqual(get_access_level(self.doc, self.stranger), "view")


BASE = "/documents/api/client/v1/documents"


class documentsClientDocumentCRUDAPITests(APITestCase):
    """POST create, GET list (owned), GET/PATCH/DELETE detail -- the core
    doc-creation/editing/rename/save flow."""

    def setUp(self):
        self.owner = accountsUserModel.objects.create_user(username="owner", email="owner@x.com", password="x")
        self.client.force_authenticate(user=self.owner)

    def test_create_sets_owner_and_defaults(self):
        response = self.client.post(f"{BASE}/create", {"file_name": "My Doc"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["file_name"], "My Doc")
        self.assertEqual(response.data["status"], "DRAFT")
        self.assertEqual(response.data["access_type"], "PRIVATE")
        self.assertEqual(response.data["my_access"], "owner")
        doc = documentsDocumentModel.objects.get(slug=response.data["slug"])
        self.assertEqual(doc.owner, self.owner)

    def test_create_defaults_file_name_when_omitted(self):
        response = self.client.post(f"{BASE}/create", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["file_name"], "Untitled document")

    def test_list_owned_returns_only_my_documents(self):
        documentsDocumentModel.objects.create(owner=self.owner, file_name="Mine")
        other = accountsUserModel.objects.create_user(username="other", email="other@x.com", password="x")
        documentsDocumentModel.objects.create(owner=other, file_name="Not mine")

        response = self.client.get(f"{BASE}?scope=owned")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["file_name"], "Mine")

    def test_list_search_by_file_name(self):
        documentsDocumentModel.objects.create(owner=self.owner, file_name="Quarterly Report")
        documentsDocumentModel.objects.create(owner=self.owner, file_name="Shopping List")

        response = self.client.get(f"{BASE}?search=quarterly")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["file_name"], "Quarterly Report")

    def test_retrieve_rename_and_edit_content(self):
        doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")

        response = self.client.get(f"{BASE}/{doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["content"], "")

        response = self.client.patch(
            f"{BASE}/{doc.slug}",
            {"file_name": "Renamed", "content": "<p>hello <strong>world</strong></p>", "status": "SAVED"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.content)
        self.assertEqual(response.data["file_name"], "Renamed")
        self.assertEqual(response.data["status"], "SAVED")
        self.assertIn("<strong>world</strong>", response.data["content"])

    def test_edit_strips_disallowed_html(self):
        doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")
        response = self.client.patch(
            f"{BASE}/{doc.slug}", {"content": "<p>hi</p><script>alert(1)</script>"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("<script>", response.data["content"])

    def test_retrieve_missing_document_404(self):
        response = self.client.get(f"{BASE}/does-not-exist")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_removes_document(self):
        doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")
        response = self.client.delete(f"{BASE}/{doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(documentsDocumentModel.objects.filter(pk=doc.pk).exists())

    def test_unauthenticated_request_is_rejected(self):
        self.client.force_authenticate(user=None)
        response = self.client.post(f"{BASE}/create", {"file_name": "x"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class documentsClientDocumentAccessAPITests(APITestCase):
    """Owner vs VIEW-share vs EDIT-share vs PUBLIC vs stranger, and that
    only the owner may flip access_type or delete."""

    def setUp(self):
        self.owner = accountsUserModel.objects.create_user(username="owner", email="owner@x.com", password="x")
        self.viewer = accountsUserModel.objects.create_user(username="viewer", email="viewer@x.com", password="x")
        self.editor = accountsUserModel.objects.create_user(username="editor", email="editor@x.com", password="x")
        self.stranger = accountsUserModel.objects.create_user(username="stranger", email="stranger@x.com", password="x")
        self.doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")
        documentsDocumentShareModel.objects.create(user_document=self.doc, user=self.viewer, type="VIEW")
        documentsDocumentShareModel.objects.create(user_document=self.doc, user=self.editor, type="EDIT")

    def test_stranger_gets_404_on_private_document(self):
        self.client.force_authenticate(user=self.stranger)
        response = self.client.get(f"{BASE}/{self.doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_viewer_can_read_but_not_edit(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f"{BASE}/{self.doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.patch(f"{BASE}/{self.doc.slug}", {"content": "<p>x</p>"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_edit_but_not_delete(self):
        self.client.force_authenticate(user=self.editor)
        response = self.client.patch(f"{BASE}/{self.doc.slug}", {"content": "<p>edited</p>"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.client.delete(f"{BASE}/{self.doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_cannot_change_access_type(self):
        self.client.force_authenticate(user=self.editor)
        response = self.client.patch(f"{BASE}/{self.doc.slug}", {"access_type": "PUBLIC"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.access_type, "PRIVATE")

    def test_owner_can_change_access_type_to_public(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(f"{BASE}/{self.doc.slug}", {"access_type": "PUBLIC"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.access_type, "PUBLIC")

    def test_public_document_is_readable_by_a_stranger(self):
        self.doc.access_type = "PUBLIC"
        self.doc.save(update_fields=["access_type"])
        self.client.force_authenticate(user=self.stranger)
        response = self.client.get(f"{BASE}/{self.doc.slug}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_public_document_still_cannot_be_edited_by_a_stranger(self):
        self.doc.access_type = "PUBLIC"
        self.doc.save(update_fields=["access_type"])
        self.client.force_authenticate(user=self.stranger)
        response = self.client.patch(f"{BASE}/{self.doc.slug}", {"content": "<p>x</p>"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_list_shared_with_me_and_shared_by_me(self):
        self.client.force_authenticate(user=self.viewer)
        response = self.client.get(f"{BASE}?scope=shared_with_me")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], self.doc.slug)

        self.client.force_authenticate(user=self.owner)
        response = self.client.get(f"{BASE}?scope=shared_by_me")
        self.assertEqual(response.data["count"], 1)

    def test_list_public_excludes_own_documents(self):
        self.doc.access_type = "PUBLIC"
        self.doc.save(update_fields=["access_type"])
        self.client.force_authenticate(user=self.owner)
        response = self.client.get(f"{BASE}?scope=public")
        self.assertEqual(response.data["count"], 0)

        self.client.force_authenticate(user=self.stranger)
        response = self.client.get(f"{BASE}?scope=public")
        self.assertEqual(response.data["count"], 1)


class documentsClientDocumentUploadAPITests(APITestCase):
    """POST /documents/upload -- the file-upload-to-editable-document flow."""

    def setUp(self):
        self.user = accountsUserModel.objects.create_user(username="owner", email="owner@x.com", password="x")
        self.client.force_authenticate(user=self.user)

    def test_upload_txt_creates_document(self):
        upload = SimpleUploadedFile("notes.txt", b"line one\nline two", content_type="text/plain")
        response = self.client.post(f"{BASE}/upload", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["file_type"], "TXT")
        self.assertEqual(response.data["file_name"], "notes")
        self.assertIn("<p>line one</p>", response.data["content"])

    def test_upload_md_converts_markdown(self):
        upload = SimpleUploadedFile("notes.md", b"# Title\n\n**bold**", content_type="text/markdown")
        response = self.client.post(f"{BASE}/upload", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("<h1>Title</h1>", response.data["content"])

    def test_upload_rejects_unsupported_extension(self):
        upload = SimpleUploadedFile("resume.pdf", b"%PDF-1.4", content_type="application/pdf")
        response = self.client.post(f"{BASE}/upload", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_requires_a_file(self):
        response = self.client.post(f"{BASE}/upload", {}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(DOCUMENT_UPLOAD_MAX_BYTES=10)
    def test_upload_rejects_oversized_file(self):
        upload = SimpleUploadedFile("notes.txt", b"more than ten bytes of content", content_type="text/plain")
        response = self.client.post(f"{BASE}/upload", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class documentsClientDocumentShareAPITests(APITestCase):
    """POST/GET/PATCH/DELETE on the share sub-resource -- owner-only
    management, by-email targeting, idempotent re-share."""

    def setUp(self):
        self.owner = accountsUserModel.objects.create_user(username="owner", email="owner@x.com", password="x")
        self.target = accountsUserModel.objects.create_user(username="target", email="target@x.com", password="x")
        self.stranger = accountsUserModel.objects.create_user(username="stranger", email="stranger@x.com", password="x")
        self.doc = documentsDocumentModel.objects.create(owner=self.owner, file_name="Doc")
        self.client.force_authenticate(user=self.owner)

    def test_share_by_email_creates_share(self):
        response = self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "target@x.com", "type": "VIEW"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.content)
        self.assertEqual(response.data["user"]["email"], "target@x.com")
        self.assertTrue(documentsDocumentShareModel.objects.filter(user_document=self.doc, user=self.target).exists())

    def test_sharing_again_upgrades_existing_share_instead_of_duplicating(self):
        self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "target@x.com", "type": "VIEW"}, format="json")
        response = self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "target@x.com", "type": "EDIT"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(documentsDocumentShareModel.objects.filter(user_document=self.doc).count(), 1)
        self.assertEqual(documentsDocumentShareModel.objects.get(user_document=self.doc).type, "EDIT")

    def test_cannot_share_with_unknown_email(self):
        response = self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "nobody@x.com", "type": "VIEW"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_share_with_self(self):
        response = self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "owner@x.com", "type": "VIEW"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_owner_cannot_share(self):
        self.client.force_authenticate(user=self.stranger)
        response = self.client.post(f"{BASE}/{self.doc.slug}/share", {"email": "target@x.com", "type": "VIEW"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_list_shares(self):
        share = documentsDocumentShareModel.objects.create(user_document=self.doc, user=self.target, type="VIEW")
        response = self.client.get(f"{BASE}/{self.doc.slug}/share")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["slug"], share.slug)

    def test_owner_can_update_and_revoke_a_share(self):
        share = documentsDocumentShareModel.objects.create(user_document=self.doc, user=self.target, type="VIEW")

        response = self.client.patch(f"{BASE}/{self.doc.slug}/share/{share.slug}", {"type": "EDIT"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["type"], "EDIT")

        response = self.client.delete(f"{BASE}/{self.doc.slug}/share/{share.slug}")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(documentsDocumentShareModel.objects.filter(pk=share.pk).exists())
