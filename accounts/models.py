import random
import string
from datetime import timedelta

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.crypto import get_random_string

# house standard §4: every staff role gets its own create_<role>_user on the
# manager (Tiar-Backend pattern), and the role itself lives as an is_<role>
# boolean on the user, not a Django Group.
STAFF_ROLES = ["superadmin", "admin", "fulfillment", "support", "finance", "marketing"]


class accountsUserManager(UserManager):
    """Adds one create_<role>_user(...) per role (house standard §4) on top
    of AbstractUser's own create_user/create_superuser, which stay exactly
    as Django provides them -- required by `createsuperuser` and admin."""

    def create_customer_user(self, phone, **extra_fields):
        extra_fields.setdefault("username", f"user_{phone}")
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_customer", True)
        return self.create_user(password=None, phone=phone, **extra_fields)

    def create_staff_user(self, username, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        return self.create_user(username=username, password=password, **extra_fields)

    def _create_role_user(self, role, username, password, **extra_fields):
        extra_fields["is_staff"] = True
        extra_fields[f"is_{role}"] = True
        return self.create_user(username=username, password=password, **extra_fields)


def _add_role_creator(role):
    def creator(self, username, password=None, **extra_fields):
        return self._create_role_user(role, username, password, **extra_fields)

    creator.__name__ = f"create_{role}_user"
    return creator


for _role in STAFF_ROLES:
    setattr(accountsUserManager, f"create_{_role}_user", _add_role_creator(_role))


class accountsUserModel(AbstractUser):
    """Unified auth for customers and staff. Role is an explicit is_<role>
    boolean per house standard §4 (Tiar-Backend pattern), not a Django
    Group -- is_staff just gates admin/staff-API access as Django expects."""

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True)
    marketing_opt_in = models.BooleanField(default=False)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, blank=True)
    comm_preferences = models.JSONField(default=dict, blank=True)  # {"email": true, "whatsapp": true, "sms": false}
    status = models.CharField(
        max_length=20,
        choices=[("active", "Active"), ("blocked", "Blocked"), ("deleted", "Deleted")],
        default="active",
    )
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)

    is_customer = models.BooleanField(default=False)
    is_superadmin = models.BooleanField(default=False)
    is_admin = models.BooleanField(default=False)
    is_fulfillment = models.BooleanField(default=False)
    is_support = models.BooleanField(default=False)
    is_finance = models.BooleanField(default=False)
    is_marketing = models.BooleanField(default=False)

    objects = accountsUserManager()

    def __str__(self):
        return self.phone or self.email or self.username

    def role_names(self):
        roles = [role for role in STAFF_ROLES if getattr(self, f"is_{role}")]
        if self.is_customer:
            roles.append("customer")
        return roles


class accountsUserProfileModel(models.Model):
    """Profile fields that don't belong on the auth model itself."""

    user = models.OneToOneField(
        accountsUserModel, on_delete=models.CASCADE, related_name="accountsUserProfileModel_user"
    )
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    avatar = models.ImageField(upload_to="accounts/avatars/", blank=True, null=True)
    bio = models.CharField(max_length=255, blank=True)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user}"


@receiver(post_save, sender=accountsUserModel)
def create_profile_and_referral_code(sender, instance, created, **kwargs):
    if not created:
        return
    accountsUserProfileModel.objects.create(user=instance)
    accountsUserReferalCodeModel.objects.create(
        owner=instance, referal_code=get_random_string(8, string.ascii_uppercase + string.digits)
    )


class accountsUserFitDetailsModel(models.Model):
    """Body measurements and fit preferences a customer saves, used for
    size recommendations. All optional -- filled in progressively, not at
    signup."""

    BODY_TYPE_CHOICES = [
        ("hourglass", "Hourglass"),
        ("pear", "Pear"),
        ("apple", "Apple"),
        ("rectangle", "Rectangle"),
        ("inverted_triangle", "Inverted Triangle"),
    ]
    BELLY_SHAPE_CHOICES = [
        ("flat", "Flat"),
        ("rounded", "Rounded"),
        ("protruding", "Protruding"),
    ]
    HIP_SHAPE_CHOICES = [
        ("narrow", "Narrow"),
        ("average", "Average"),
        ("wide", "Wide"),
    ]
    FIT_PREFERENCE_CHOICES = [
        ("tight", "Tight"),
        ("fitted", "Fitted"),
        ("regular", "Regular"),
        ("relaxed", "Relaxed"),
        ("oversized", "Oversized"),
    ]

    user = models.OneToOneField(
        accountsUserModel, on_delete=models.CASCADE, related_name="accountsUserFitDetailsModel_user"
    )
    age = models.PositiveIntegerField(null=True, blank=True)
    height = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # cm
    weight = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # kg
    bust = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # cm
    waist = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # cm
    hip = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # cm
    inseam = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)  # cm
    body_type = models.CharField(max_length=20, choices=BODY_TYPE_CHOICES, blank=True)
    belly_shape = models.CharField(max_length=20, choices=BELLY_SHAPE_CHOICES, blank=True)
    hip_shape = models.CharField(max_length=20, choices=HIP_SHAPE_CHOICES, blank=True)
    fit_preference = models.CharField(max_length=20, choices=FIT_PREFERENCE_CHOICES, blank=True)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"FitDetails<{self.user}>"


class accountsAddressModel(models.Model):
    TYPE_CHOICES = [("home", "Home"), ("work", "Work")]

    customer = models.ForeignKey(
        accountsUserModel, on_delete=models.CASCADE, related_name="accountsAddressModel_customer"
    )
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15)
    line1 = models.CharField(max_length=255)
    line2 = models.CharField(max_length=255, blank=True)
    landmark = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=6)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="home")
    is_default = models.BooleanField(default=False)
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name}, {self.city} {self.pincode}"


class accountsPhoneOTPModel(models.Model):
    """Customer login OTP (S-18). SMS send is stubbed -- swap in
    MSG91/Twilio in notifications app when that integration lands."""

    phone = models.CharField(max_length=15, db_index=True)
    code = models.CharField(max_length=6)
    date_created = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveIntegerField(default=0)
    consumed = models.BooleanField(default=False)

    @classmethod
    def issue(cls, phone):
        code = f"{random.randint(0, 999999):06d}"
        return cls.objects.create(phone=phone, code=code)

    def is_expired(self):
        return timezone.now() - self.date_created > timedelta(minutes=5)


class accountsEmailOTPModel(models.Model):
    """Customer login/signup OTP, email variant of accountsPhoneOTPModel.
    Email send is stubbed the same way -- swap in a real provider when
    notifications lands."""

    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=6)
    date_created = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveIntegerField(default=0)
    consumed = models.BooleanField(default=False)

    @classmethod
    def issue(cls, email):
        code = f"{random.randint(0, 999999):06d}"
        return cls.objects.create(email=email, code=code)

    def is_expired(self):
        return timezone.now() - self.date_created > timedelta(minutes=5)


class accountsPasswordResetOTPModel(models.Model):
    """Forgot-password OTP, shared by customer and staff logins (both
    authenticate by email/password). Email send is stubbed the same way as
    accountsPhoneOTPModel -- swap in a real provider when notifications
    lands."""

    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=6)
    date_created = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveIntegerField(default=0)
    consumed = models.BooleanField(default=False)

    @classmethod
    def issue(cls, email):
        code = f"{random.randint(0, 999999):06d}"
        return cls.objects.create(email=email, code=code)

    def is_expired(self):
        return timezone.now() - self.date_created > timedelta(minutes=15)


class accountsUserReferalCodeModel(models.Model):
    """One auto-issued referral code per user, created in the post_save
    receiver above alongside their profile."""

    owner = models.OneToOneField(
        accountsUserModel, on_delete=models.CASCADE, related_name="accountsUserReferalCodeModel_owner"
    )
    referal_code = models.CharField(max_length=20, unique=True)
    users_used = models.ManyToManyField(
        accountsUserModel, related_name="accountsUserReferalCodeModel_users_used", blank=True
    )
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.referal_code
