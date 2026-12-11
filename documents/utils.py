"""Enums (house `EnumTypes` pattern) and the owner/share access check shared
across every documents view."""

from enum import Enum


class DocumentStatusEnumTypes(Enum):
    DRAFT = "DRAFT"
    SAVED = "SAVED"

    @classmethod
    def choices(cls):
        return [(key.value, key.name) for key in cls]


class DocumentAccessEnumTypes(Enum):
    PRIVATE = "PRIVATE"
    PUBLIC = "PUBLIC"

    @classmethod
    def choices(cls):
        return [(key.value, key.name) for key in cls]


class DocumentFileTypeEnumTypes(Enum):
    NATIVE = "NATIVE"  # created in-browser, no source file
    TXT = "TXT"
    MD = "MD"
    DOCX = "DOCX"

    @classmethod
    def choices(cls):
        return [(key.value, key.name) for key in cls]


class DocumentShareTypeEnumTypes(Enum):
    VIEW = "VIEW"
    EDIT = "EDIT"

    @classmethod
    def choices(cls):
        return [(key.value, key.name) for key in cls]


def get_access_level(doc, user):
    """Returns "owner" / "edit" / "view" / None for `user` on `doc`.

    PUBLIC means visible to any authenticated platform user, not an
    anonymous internet visitor -- every documents endpoint stays behind
    JWT auth, no new anonymous surface to secure.
    """
    if user is None or not user.is_authenticated:
        return None
    if doc.owner_id == user.id:
        return "owner"
    share = doc.documentsDocumentShareModel_user_document.filter(user=user).first()
    if share:
        return share.type.lower()
    if doc.access_type == DocumentAccessEnumTypes.PUBLIC.value:
        return "view"
    return None


def can_view(doc, user):
    return get_access_level(doc, user) is not None


def can_edit(doc, user):
    return get_access_level(doc, user) in ("owner", "edit")
