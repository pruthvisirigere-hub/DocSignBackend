from django.contrib.auth import get_user_model
from rest_framework import serializers

from ..imports import sanitize_html
from ..models import documentsDocumentModel, documentsDocumentShareModel
from ..utils import get_access_level

accountsUserModel = get_user_model()


def _user_brief(user):
    return {"id": user.id, "email": user.email, "username": user.username}


class documentsClientDocumentListSerializer(serializers.ModelSerializer):
    """Table-row shape for the list endpoint -- no `content` here, keeps the
    list payload light; the detail endpoint adds it."""

    owner = serializers.SerializerMethodField()
    my_access = serializers.SerializerMethodField()

    class Meta:
        model = documentsDocumentModel
        fields = [
            "slug", "file_name", "file_type", "status", "access_type",
            "owner", "my_access", "date_created", "date_updated",
        ]

    def get_owner(self, obj):
        return _user_brief(obj.owner)

    def get_my_access(self, obj):
        request = self.context.get("request")
        return get_access_level(obj, request.user if request else None)


class documentsClientDocumentDetailSerializer(documentsClientDocumentListSerializer):
    file = serializers.SerializerMethodField()

    class Meta(documentsClientDocumentListSerializer.Meta):
        fields = documentsClientDocumentListSerializer.Meta.fields + ["content", "file"]

    def get_file(self, obj):
        if not obj.file:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url

    def validate_content(self, value):
        return sanitize_html(value)

    def update(self, instance, validated_data):
        # access_type is owner-only -- the view already blocked non-owners
        # from reaching PATCH at all for a PRIVATE doc, but an editor with
        # share-level access must still never be able to flip it to PUBLIC.
        request = self.context["request"]
        if get_access_level(instance, request.user) != "owner":
            validated_data.pop("access_type", None)
        return super().update(instance, validated_data)


class documentsClientDocumentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = documentsDocumentModel
        fields = ["file_name"]


class documentsClientDocumentShareSerializer(serializers.ModelSerializer):
    """Create/list shape -- shares by the target user's email."""

    user = serializers.SerializerMethodField()
    email = serializers.EmailField(write_only=True)

    class Meta:
        model = documentsDocumentShareModel
        fields = ["slug", "email", "user", "type", "date_created"]
        read_only_fields = ["slug", "date_created"]

    def get_user(self, obj):
        return _user_brief(obj.user)

    def validate_email(self, value):
        value = value.strip().lower()
        user = accountsUserModel.objects.filter(email=value).first()
        if user is None:
            raise serializers.ValidationError("No user found with this email.")
        self._target_user = user
        return value

    def validate(self, attrs):
        doc = self.context["document"]
        if getattr(self, "_target_user", None) and self._target_user.id == doc.owner_id:
            raise serializers.ValidationError("You already own this document.")
        return attrs

    def create(self, validated_data):
        validated_data.pop("email", None)
        doc = self.context["document"]
        share, _ = documentsDocumentShareModel.objects.update_or_create(
            user_document=doc, user=self._target_user, defaults={"type": validated_data["type"]}
        )
        return share


class documentsClientDocumentShareUpdateSerializer(serializers.ModelSerializer):
    """PATCHing an existing share only ever changes its access level."""

    class Meta:
        model = documentsDocumentShareModel
        fields = ["type"]
