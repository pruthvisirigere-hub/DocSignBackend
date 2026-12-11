from django.conf import settings
from django.db import models
from django.db.models.signals import pre_save
from django.dispatch import receiver

from docspace_core.utils import unique_slug_generator

from .utils import (
    DocumentAccessEnumTypes,
    DocumentFileTypeEnumTypes,
    DocumentShareTypeEnumTypes,
    DocumentStatusEnumTypes,
)


class documentsDocumentModel(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documentsDocumentModel_owner"
    )
    file_name = models.CharField(max_length=255, default="Untitled document")
    file = models.FileField(upload_to="documents/uploads/", null=True, blank=True)
    file_type = models.CharField(
        max_length=10, choices=DocumentFileTypeEnumTypes.choices(), default=DocumentFileTypeEnumTypes.NATIVE.value
    )
    content = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=10, choices=DocumentStatusEnumTypes.choices(), default=DocumentStatusEnumTypes.DRAFT.value
    )
    access_type = models.CharField(
        max_length=10, choices=DocumentAccessEnumTypes.choices(), default=DocumentAccessEnumTypes.PRIVATE.value
    )
    slug = models.SlugField(max_length=250, null=True, blank=True, unique=True)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.file_name


class documentsDocumentShareModel(models.Model):
    user_document = models.ForeignKey(
        documentsDocumentModel, on_delete=models.CASCADE, related_name="documentsDocumentShareModel_user_document"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documentsDocumentShareModel_user"
    )
    type = models.CharField(
        max_length=10, choices=DocumentShareTypeEnumTypes.choices(), default=DocumentShareTypeEnumTypes.VIEW.value
    )
    slug = models.SlugField(max_length=250, null=True, blank=True, unique=True)
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user_document", "user")

    def __str__(self):
        return f"{self.user_document} -> {self.user} ({self.type})"


@receiver(pre_save, sender=documentsDocumentModel)
def documents_document_slug_pre_save(sender, instance, *args, **kwargs):
    if not instance.slug:
        instance.slug = unique_slug_generator(documentsDocumentModel, instance.file_name, instance.pk)


@receiver(pre_save, sender=documentsDocumentShareModel)
def documents_document_share_slug_pre_save(sender, instance, *args, **kwargs):
    if not instance.slug:
        instance.slug = unique_slug_generator(
            documentsDocumentShareModel, f"{instance.user_document_id}-{instance.user_id}", instance.pk
        )
