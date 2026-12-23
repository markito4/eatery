import logging
from datetime import timedelta

from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    PermissionDenied,
    Throttled,
)
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import OTPChallenge, PhoneAccount
from .serializers import (
    OTPVerifySerializer,
    PhoneNumberSerializer,
    SMSOrderPreferenceSerializer,
)
from .services import request_otp
from .sms import SMSDeliveryError

OTP_TTL = timedelta(minutes=5)
OTP_MAX_FAILED_ATTEMPTS = 5
logger = logging.getLogger(__name__)


class SMSDeliveryUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = (
        "The verification message could not be sent. Please try again later."
    )
    default_code = "sms_delivery_unavailable"


class OTPRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_request"

    def post(self, request):
        serializer = PhoneNumberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            sent = request_otp(serializer.validated_data["phone_number"])
        except SMSDeliveryError as error:
            logger.exception("OTP SMS delivery failed")
            raise SMSDeliveryUnavailable() from error
        if not sent:
            raise Throttled(
                detail="Please wait before requesting another verification code."
            )

        return Response(
            {
                "detail": (
                    "If an account exists for this phone number, "
                    "a verification code was sent."
                ),
                "expires_in": int(OTP_TTL.total_seconds()),
                "resend_after": 60,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_verify"

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone_number = serializer.validated_data["phone_number"]
        digest = salted_hmac("eatery.otp.phone", phone_number).hexdigest()
        now = timezone.now()

        result = None
        too_many_attempts = False
        with transaction.atomic():
            challenge = (
                OTPChallenge.objects.select_for_update()
                .select_related("user")
                .filter(phone_digest=digest)
                .first()
            )
            if challenge is not None:
                if challenge.failed_attempts >= OTP_MAX_FAILED_ATTEMPTS:
                    too_many_attempts = True
                elif (
                    challenge.user_id is not None
                    and challenge.user.is_active
                    and challenge.expires_at > now
                ):
                    account = PhoneAccount.objects.filter(
                        user=challenge.user
                    ).first()
                    if account is not None and check_password(
                        serializer.validated_data["code"],
                        challenge.code_hash,
                    ):
                        refresh = RefreshToken.for_user(challenge.user)
                        refresh["role"] = account.role
                        result = {
                            "refresh": str(refresh),
                            "access": str(refresh.access_token),
                            "role": account.role,
                        }
                        challenge.code_hash = ""
                        challenge.expires_at = now
                        challenge.failed_attempts = 0
                        challenge.save(
                            update_fields=[
                                "code_hash",
                                "expires_at",
                                "failed_attempts",
                            ]
                        )
                    else:
                        challenge.failed_attempts += 1
                        challenge.save(update_fields=["failed_attempts"])
                else:
                    challenge.failed_attempts += 1
                    challenge.save(update_fields=["failed_attempts"])

        if too_many_attempts:
            raise Throttled(detail="Too many incorrect codes. Request a new code.")
        if result is None:
            raise AuthenticationFailed("The verification code is invalid or expired.")
        return Response(result, status=status.HTTP_200_OK)


class CurrentAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        account = PhoneAccount.objects.filter(user=request.user).first()
        if account is None:
            raise AuthenticationFailed("Account details are unavailable.")
        return Response(
            {
                "id": request.user.pk,
                "display_name": (
                    request.user.get_full_name() or account.phone_number
                ),
                "phone_number": account.phone_number,
                "role": account.role,
                "sms_order_updates_enabled": account.sms_order_updates_enabled,
            }
        )

    def patch(self, request):
        account = PhoneAccount.objects.filter(user=request.user).first()
        if account is None:
            raise AuthenticationFailed("Account details are unavailable.")
        if account.role != PhoneAccount.Role.BUYER:
            raise PermissionDenied("Only buyer accounts can change SMS preferences.")

        serializer = SMSOrderPreferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account.sms_order_updates_enabled = serializer.validated_data[
            "sms_order_updates_enabled"
        ]
        account.save(update_fields=("sms_order_updates_enabled",))
        return Response(
            {"sms_order_updates_enabled": account.sms_order_updates_enabled}
        )
