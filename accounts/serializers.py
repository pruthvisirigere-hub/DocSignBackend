"""Shared, audience-agnostic serializer (house standard §2: app-level
views/serializers that aren't admin/client specific are rare, but this is
exactly that case -- MeSerializer backs the same /me endpoint for both
customer and staff sessions)."""

from rest_framework import serializers

from .models import STAFF_ROLES, accountsAddressModel, accountsUserFitDetailsModel, accountsUserModel


class accountsMeModelSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    is_staff = serializers.BooleanField(read_only=True)
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = accountsUserModel
        fields = [
            "id", "username", "email", "phone", "first_name", "last_name",
            "date_of_birth", "gender", "marketing_opt_in", "comm_preferences",
            "is_staff", "roles", "has_password",
        ]
        read_only_fields = ["id", "username"]

    def get_roles(self, obj):
        return obj.role_names()

    def get_has_password(self, obj):
        return obj.has_usable_password()


class accountsAdminStaffCreateSerializer(serializers.Serializer):
    """Input for the one admin endpoint that creates every kind of staff
    account (house standard §4) -- `role` picks which is_<role> boolean and
    create_<role>_user manager method to use."""

    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=STAFF_ROLES)
    first_name = serializers.CharField(required=False, allow_blank=True, default="")
    last_name = serializers.CharField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(required=False, allow_blank=True, default="")
    gender = serializers.CharField(required=False, allow_blank=True, default="")
    date_of_birth = serializers.DateField(required=False, allow_null=True, default=None)

    def validate_email(self, value):
        value = value.strip().lower()
        if accountsUserModel.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_phone(self, value):
        value = value.strip()
        if value and accountsUserModel.objects.filter(phone=value).exists():
            raise serializers.ValidationError("A user with this phone already exists.")
        return value


class accountsAdminUserListSerializer(serializers.ModelSerializer):
    """Table row shape for the admin console's staff and customer list
    endpoints -- same shape for both, since `roles` already covers
    "customer" (see role_names) as well as every staff role.

    `name`/`avatar`/`bio` read from accountsUserProfileModel (every user
    gets one via the post_save signal in models.py) rather than
    AbstractUser's own first_name/last_name on accountsUserModel itself --
    the profile model is the real source of truth for those. Everything
    else here is a plain field already on accountsUserModel."""

    name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    last_active = serializers.DateTimeField(source="last_login", read_only=True)

    class Meta:
        model = accountsUserModel
        fields = [
            "id", "name", "email", "phone", "date_of_birth", "gender",
            "marketing_opt_in", "comm_preferences", "status", "last_active",
            "roles", "avatar", "bio",
        ]

    def _profile(self, obj):
        # The reverse OneToOne accessor raises DoesNotExist (which Django
        # makes an AttributeError subclass specifically so getattr/hasattr
        # work) if the signal somehow hasn't run yet -- treat that as "no
        # profile" rather than a 500.
        return getattr(obj, "accountsUserProfileModel_user", None)

    def get_name(self, obj):
        profile = self._profile(obj)
        full_name = f"{profile.first_name} {profile.last_name}".strip() if profile else ""
        return full_name or obj.username

    def get_avatar(self, obj):
        profile = self._profile(obj)
        if not profile or not profile.avatar:
            return None
        request = self.context.get("request")
        url = profile.avatar.url
        return request.build_absolute_uri(url) if request else url

    def get_bio(self, obj):
        profile = self._profile(obj)
        return profile.bio if profile else ""

    def get_roles(self, obj):
        return obj.role_names()


class accountsUserFitDetailsSerializer(serializers.ModelSerializer):
    """The signed-in customer's own body measurements and fit preferences
    (account page "fit details" card) -- `user` is set from request.user in
    the view, never from client input."""

    class Meta:
        model = accountsUserFitDetailsModel
        fields = [
            "age", "height", "weight", "bust", "waist", "hip", "inseam",
            "body_type", "belly_shape", "hip_shape", "fit_preference", "date_created",
        ]
        read_only_fields = ["date_created"]


class accountsAddressSerializer(serializers.ModelSerializer):
    """Customer's own saved addresses (account page + checkout). `customer`
    is set from request.user in the view, never from client input."""

    class Meta:
        model = accountsAddressModel
        fields = [
            "id", "name", "phone", "line1", "line2", "landmark",
            "city", "state", "pincode", "type", "is_default", "date_created",
        ]
        read_only_fields = ["id", "date_created"]
