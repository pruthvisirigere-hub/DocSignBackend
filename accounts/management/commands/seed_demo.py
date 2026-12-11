"""Seed demo accounts so reviewers can sign in without email OTP.

Idempotent: safe to run on every deploy. Creates demo + reviewer users
and a welcome document owned by demo and shared with reviewer (edit).
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from documents.models import documentsDocumentModel, documentsDocumentShareModel

DEMO_PASSWORD = "DocSpaceDemo2026!"


class Command(BaseCommand):
    help = "Seed demo/reviewer accounts and a welcome document (idempotent)."

    def handle(self, *args, **options):
        User = get_user_model()
        demo, _ = User.objects.get_or_create(
            username="demo",
            defaults={"email": "demo@docspace.app", "is_customer": True},
        )
        demo.set_password(DEMO_PASSWORD)
        demo.is_active = True
        demo.save()

        reviewer, _ = User.objects.get_or_create(
            username="reviewer",
            defaults={"email": "reviewer@docspace.app", "is_customer": True},
        )
        reviewer.set_password(DEMO_PASSWORD)
        reviewer.is_active = True
        reviewer.save()

        doc, _ = documentsDocumentModel.objects.get_or_create(
            owner=demo,
            file_name="Welcome to DocSpace",
            defaults={
                "content": (
                    "<h1>Welcome to DocSpace</h1>"
                    "<p>This document is owned by the demo account and shared "
                    "with the reviewer account with edit access. Try editing "
                    "it, then check Shared with me as the reviewer.</p>"
                )
            },
        )
        documentsDocumentShareModel.objects.get_or_create(
            user_document=doc, user=reviewer, defaults={"type": "EDIT"}
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"seeded {demo.email}, {reviewer.email}, {doc.file_name}"
            )
        )
