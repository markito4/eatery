from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import RegexValidator
from django.db import models


phone_number_validator = RegexValidator(
    regex=r"^\+[1-9][0-9]{7,14}$",
    message="Enter a phone number in international format, such as +233241234567.",
)


class PhoneAccount(models.Model):
    class Role(models.TextChoices):
        BUYER = "buyer", "Buyer"
        VENDOR = "vendor", "Vendor"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="phone_account",
    )
    phone_number = models.CharField(
        max_length=16,
        unique=True,
        validators=[phone_number_validator],
        help_text="Use international format, for example +233241234567.",
    )
    role = models.CharField(
        max_length=6,
        choices=Role.choices,
        default=Role.BUYER,
    )
    sms_order_updates_enabled = models.BooleanField(
        default=False,
        help_text="The buyer has opted in to order-status SMS updates.",
    )
    vendor_slot = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        editable=False,
        unique=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.role == self.Role.VENDOR and type(self).objects.exclude(
            pk=self.pk
        ).filter(role=self.Role.VENDOR).exists():
            raise DjangoValidationError(
                {"role": "Only one vendor account is allowed."}
            )

    def save(self, *args, **kwargs):
        self.vendor_slot = 1 if self.role == self.Role.VENDOR else None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"vendor_slot"}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.phone_number} ({self.role})"


class OTPChallenge(models.Model):
    phone_digest = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="otp_challenges",
    )
    code_hash = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    last_requested_at = models.DateTimeField(null=True, blank=True)
    window_started_at = models.DateTimeField(null=True, blank=True)
    requests_in_window = models.PositiveSmallIntegerField(default=0)
    failed_attempts = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"OTP challenge {self.pk}"
