import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.module_loading import import_string

from .sms import SMSDeliveryError
from .models import OTPChallenge, PhoneAccount

OTP_TTL = timedelta(minutes=5)
OTP_RESEND_COOLDOWN = timedelta(seconds=60)
OTP_REQUEST_WINDOW = timedelta(hours=1)
OTP_MAX_REQUESTS_PER_WINDOW = 5


def _phone_digest(phone_number: str) -> str:
    return salted_hmac("eatery.otp.phone", phone_number).hexdigest()


def _new_challenge(phone_digest: str, user_id: int | None) -> OTPChallenge:
    try:
        with transaction.atomic():
            return OTPChallenge.objects.create(
                phone_digest=phone_digest,
                user_id=user_id,
                expires_at=timezone.now(),
            )
    except IntegrityError:
        return OTPChallenge.objects.select_for_update().get(
            phone_digest=phone_digest
        )


def request_otp(phone_number: str) -> bool:
    account = (
        PhoneAccount.objects.select_related("user")
        .filter(phone_number=phone_number, user__is_active=True)
        .first()
    )
    now = timezone.now()
    digest = _phone_digest(phone_number)

    with transaction.atomic():
        challenge = (
            OTPChallenge.objects.select_for_update()
            .filter(phone_digest=digest)
            .first()
        )
        if challenge is None:
            challenge = _new_challenge(
                digest,
                account.user_id if account is not None else None,
            )

        if (
            challenge.last_requested_at is not None
            and now - challenge.last_requested_at < OTP_RESEND_COOLDOWN
        ):
            return False

        if (
            challenge.window_started_at is None
            or now - challenge.window_started_at >= OTP_REQUEST_WINDOW
        ):
            challenge.window_started_at = now
            challenge.requests_in_window = 0

        if challenge.requests_in_window >= OTP_MAX_REQUESTS_PER_WINDOW:
            return False

        challenge.user = account.user if account is not None else None
        challenge.last_requested_at = now
        challenge.requests_in_window += 1
        challenge.failed_attempts = 0

        code = f"{secrets.randbelow(1_000_000):06d}"
        challenge.code_hash = make_password(code)
        challenge.expires_at = now + OTP_TTL if account is not None else now
        challenge.save()

    if account is not None:
        try:
            backend_class = import_string(settings.ORDER_SMS_BACKEND)
            backend = backend_class()
            backend.send(
                phone_number,
                f"Your Eatery verification code is {code}. It expires in 5 minutes.",
            )
        except SMSDeliveryError:
            OTPChallenge.objects.filter(phone_digest=digest).update(
                code_hash="",
                expires_at=timezone.now(),
            )
            raise
    return True
