import re
import base64
import json
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from .models import OTPChallenge, PhoneAccount
from .phone_numbers import normalize_phone_number
from .sms import (
    HubtelSMSBackend,
    MnotifySMSBackend,
    MnotifyWithConsoleSMSBackend,
    SMSDeliveryError,
)


class PhoneNumberTests(TestCase):
    def test_normalizes_common_ghanaian_number_formats(self):
        self.assertEqual(normalize_phone_number("024 123 4567"), "+233241234567")
        self.assertEqual(normalize_phone_number("233241234567"), "+233241234567")

    def test_rejects_invalid_phone_number(self):
        with self.assertRaises(ValidationError):
            normalize_phone_number("not a phone number")


class HubtelSMSBackendTests(SimpleTestCase):
    @override_settings(
        HUBTEL_SMS_CLIENT_ID="test-client",
        HUBTEL_SMS_CLIENT_SECRET="test-secret",
        HUBTEL_SMS_SENDER_ID="Eatery",
        HUBTEL_SMS_BASE_URL="https://sms.hubtel.com",
        HUBTEL_SMS_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_posts_sms_with_basic_auth_and_international_destination(
        self,
        urlopen,
    ):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": 0, "messageId": "test-message"}
        ).encode()

        HubtelSMSBackend().send(
            "+233241234567",
            "Your verification code is 123456.",
        )

        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://sms.hubtel.com/v1/messages/send",
        )
        self.assertEqual(
            request.get_header("Authorization"),
            "Basic "
            + base64.b64encode(b"test-client:test-secret").decode("ascii"),
        )
        self.assertEqual(
            json.loads(request.data),
            {
                "From": "Eatery",
                "To": "233241234567",
                "Content": "Your verification code is 123456.",
            },
        )
        self.assertNotIn("test-secret", request.full_url)

    @override_settings(
        HUBTEL_SMS_CLIENT_ID="test-client",
        HUBTEL_SMS_CLIENT_SECRET="test-secret",
        HUBTEL_SMS_SENDER_ID="Eatery",
        HUBTEL_SMS_BASE_URL="https://sms.hubtel.com",
        HUBTEL_SMS_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_rejects_unsuccessful_hubtel_business_response(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": 2, "statusDescription": "Invalid Source address"}
        ).encode()

        with self.assertRaisesRegex(SMSDeliveryError, "Invalid Source address"):
            HubtelSMSBackend().send("+233241234567", "Test message")

    @override_settings(
        HUBTEL_SMS_CLIENT_ID="test-client",
        HUBTEL_SMS_CLIENT_SECRET="test-secret",
        HUBTEL_SMS_SENDER_ID="Eatery",
        HUBTEL_SMS_BASE_URL="https://sms.hubtel.com",
        HUBTEL_SMS_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen", side_effect=URLError("connection failed"))
    def test_reports_hubtel_network_errors(self, _urlopen):
        with self.assertRaisesRegex(SMSDeliveryError, "could not be reached"):
            HubtelSMSBackend().send("+233241234567", "Test message")


class MnotifySMSBackendTests(SimpleTestCase):
    @override_settings(
        MNOTIFY_API_KEY="test-api-key",
        MNOTIFY_SENDER_ID="Eatery",
        MNOTIFY_BASE_URL="https://api.mnotify.com",
        MNOTIFY_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_sends_local_ghana_sms_and_marks_otp_purpose(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": "success", "code": "2000"}
        ).encode()

        MnotifySMSBackend().send(
            "+233241234567",
            "Your verification code is 123456.",
            sms_type="otp",
        )

        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url.split("?", maxsplit=1)[0],
            "https://api.mnotify.com/api/sms/quick",
        )
        self.assertEqual(
            parse_qs(urlsplit(request.full_url).query),
            {"key": ["test-api-key"]},
        )
        self.assertEqual(
            json.loads(request.data),
            {
                "recipient": ["0241234567"],
                "sender": "Eatery",
                "message": "Your verification code is 123456.",
                "is_schedule": False,
                "schedule_date": "",
                "sms_type": "otp",
            },
        )

    @override_settings(
        MNOTIFY_API_KEY="test-api-key",
        MNOTIFY_SENDER_ID="Eatery",
        MNOTIFY_BASE_URL="https://api.mnotify.com",
        MNOTIFY_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_rejects_unsuccessful_mnotify_business_response(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": "error", "message": "Insufficient balance"}
        ).encode()

        with self.assertRaisesRegex(SMSDeliveryError, "Insufficient balance"):
            MnotifySMSBackend().send("+233241234567", "Order ready.")


class MnotifyWithConsoleSMSBackendTests(SimpleTestCase):
    @override_settings(DEBUG=True)
    @patch("accounts.sms.MnotifySMSBackend.send")
    def test_sends_via_mnotify_and_mirrors_otp_to_console(self, mnotify_send):
        output = StringIO()

        with redirect_stdout(output):
            MnotifyWithConsoleSMSBackend().send(
                "+233241234567",
                "Your verification code is 123456.",
                sms_type="otp",
            )

        mnotify_send.assert_called_once_with(
            "+233241234567",
            "Your verification code is 123456.",
            sms_type="otp",
        )
        self.assertIn("123456", output.getvalue())

    @override_settings(DEBUG=True)
    @patch(
        "accounts.sms.MnotifySMSBackend.send",
        side_effect=SMSDeliveryError("MNotify unavailable"),
    )
    def test_falls_back_to_console_when_mnotify_fails(self, _mnotify_send):
        output = StringIO()

        with redirect_stdout(output):
            MnotifyWithConsoleSMSBackend().send(
                "+233241234567",
                "Your verification code is 123456.",
                sms_type="otp",
            )

        self.assertIn("development-only console fallback", output.getvalue())
        self.assertIn("123456", output.getvalue())

    @override_settings(DEBUG=False)
    @patch(
        "accounts.sms.MnotifySMSBackend.send",
        side_effect=SMSDeliveryError("MNotify unavailable"),
    )
    @patch("accounts.sms.ConsoleSMSBackend.send")
    def test_never_falls_back_to_console_in_production(
        self,
        console_send,
        _mnotify_send,
    ):
        with self.assertRaisesRegex(SMSDeliveryError, "MNotify unavailable"):
            MnotifyWithConsoleSMSBackend().send(
                "+233241234567",
                "Your verification code is 123456.",
                sms_type="otp",
            )

        console_send.assert_not_called()


class OTPAuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username="buyer", password="unused")
        PhoneAccount.objects.create(
            user=self.user,
            phone_number="+233241234567",
            role=PhoneAccount.Role.BUYER,
        )

    def _request_code(self, phone_number="+233241234567"):
        return self.client.post(
            "/api/auth/otp/request/",
            {"phone_number": phone_number},
            format="json",
        )

    def test_only_one_vendor_account_can_be_created(self):
        vendor_user = User.objects.create_user(username="vendor", password="unused")
        PhoneAccount.objects.create(
            user=vendor_user,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        another_user = User.objects.create_user(username="vendor2", password="unused")
        another_account = PhoneAccount(
            user=another_user,
            phone_number="+233551234567",
            role=PhoneAccount.Role.VENDOR,
        )

        with self.assertRaises(DjangoValidationError):
            another_account.full_clean()

    def test_existing_user_can_exchange_hashed_otp_for_role_jwts(self):
        with patch("accounts.sms.ConsoleSMSBackend.send") as send_sms:
            response = self._request_code()

        self.assertEqual(response.status_code, 202)
        code = re.search(r"\b\d{6}\b", send_sms.call_args.args[1]).group()
        digest = salted_hmac(
            "eatery.otp.phone",
            "+233241234567",
        ).hexdigest()
        challenge = OTPChallenge.objects.get(phone_digest=digest)
        self.assertNotEqual(challenge.code_hash, code)
        self.assertTrue(check_password(code, challenge.code_hash))

        verified = self.client.post(
            "/api/auth/otp/verify/",
            {"phone_number": "0241234567", "code": code},
            format="json",
        )

        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.data["role"], "buyer")
        self.assertEqual(AccessToken(verified.data["access"])["role"], "buyer")
        self.assertEqual(RefreshToken(verified.data["refresh"])["role"], "buyer")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {verified.data['access']}"
        )
        current_account = self.client.get("/api/auth/me/")
        self.assertEqual(current_account.status_code, 200)
        self.assertEqual(current_account.data["phone_number"], "+233241234567")
        self.assertEqual(current_account.data["role"], "buyer")
        refreshed = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": verified.data["refresh"]},
            format="json",
        )
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(AccessToken(refreshed.data["access"])["role"], "buyer")
        challenge.refresh_from_db()
        self.assertEqual(challenge.code_hash, "")
        self.assertEqual(
            self.client.post(
                "/api/auth/otp/verify/",
                {"phone_number": "+233241234567", "code": code},
                format="json",
            ).status_code,
            401,
        )

    def test_unknown_phone_has_generic_response_and_no_sms(self):
        with patch("accounts.sms.ConsoleSMSBackend.send") as send_sms:
            known = self._request_code()
            unknown = self._request_code("+233201234567")

        self.assertEqual(known.status_code, 202)
        self.assertEqual(unknown.status_code, 202)
        self.assertEqual(known.data, unknown.data)
        send_sms.assert_called_once()

    def test_phone_number_cooldown_applies_to_unknown_numbers_too(self):
        self.assertEqual(self._request_code("+233201234567").status_code, 202)
        self.assertEqual(self._request_code("+233201234567").status_code, 429)

    def test_buyer_can_opt_in_and_opt_out_of_order_sms(self):
        self.client.force_authenticate(self.user)
        self.assertFalse(
            self.client.get("/api/auth/me/").data["sms_order_updates_enabled"]
        )

        enabled = self.client.patch(
            "/api/auth/me/",
            {"sms_order_updates_enabled": True},
            format="json",
        )
        self.assertEqual(enabled.status_code, 200)
        self.assertTrue(enabled.data["sms_order_updates_enabled"])

        disabled = self.client.patch(
            "/api/auth/me/",
            {"sms_order_updates_enabled": False},
            format="json",
        )
        self.assertEqual(disabled.status_code, 200)
        self.assertFalse(disabled.data["sms_order_updates_enabled"])

    def test_vendor_cannot_enable_customer_order_sms(self):
        vendor = User.objects.create_user(username="vendor", password="unused")
        PhoneAccount.objects.create(
            user=vendor,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        self.client.force_authenticate(vendor)

        response = self.client.patch(
            "/api/auth/me/",
            {"sms_order_updates_enabled": True},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    @override_settings(
        ORDER_SMS_BACKEND="accounts.sms.HubtelSMSBackend",
        HUBTEL_SMS_CLIENT_ID="test-client",
        HUBTEL_SMS_CLIENT_SECRET="test-secret",
        HUBTEL_SMS_SENDER_ID="Eatery",
        HUBTEL_SMS_BASE_URL="https://sms.hubtel.com",
        HUBTEL_SMS_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen", side_effect=URLError("connection failed"))
    def test_sms_delivery_failure_is_returned_and_invalidates_the_code(
        self,
        _urlopen,
    ):
        with self.assertLogs("accounts.views", level="ERROR"):
            response = self._request_code()

        self.assertEqual(response.status_code, 503)
        digest = salted_hmac(
            "eatery.otp.phone",
            "+233241234567",
        ).hexdigest()
        challenge = OTPChallenge.objects.get(phone_digest=digest)
        self.assertEqual(challenge.code_hash, "")
        self.assertLessEqual(challenge.expires_at, timezone.now())

    @override_settings(
        OTP_SMS_BACKEND="accounts.sms.HubtelSMSBackend",
        ORDER_SMS_BACKEND="accounts.sms.MnotifySMSBackend",
        MNOTIFY_API_KEY="test-api-key",
        MNOTIFY_SENDER_ID="Eatery",
        MNOTIFY_BASE_URL="https://api.mnotify.com",
        MNOTIFY_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_otp_request_uses_order_sms_backend_standard_message(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": "success", "code": "2000"}
        ).encode()

        result = self._request_code()

        self.assertEqual(result.status_code, 202)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertTrue(
            payload["message"].startswith("Your Eatery verification code is ")
        )
        self.assertNotIn("sms_type", payload)

    @override_settings(
        ORDER_SMS_BACKEND="accounts.sms.MnotifySMSBackend",
        MNOTIFY_API_KEY="test-api-key",
        MNOTIFY_SENDER_ID="Eatery",
        MNOTIFY_BASE_URL="https://api.mnotify.com",
        MNOTIFY_TIMEOUT=10,
    )
    @patch("accounts.sms.urlopen")
    def test_mnotify_otp_can_complete_app_login(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"status": "success", "code": "2000"}
        ).encode()

        requested = self._request_code()
        sms_message = json.loads(urlopen.call_args.args[0].data)["message"]
        code = re.search(r"\b\d{6}\b", sms_message).group()
        verified = self.client.post(
            "/api/auth/otp/verify/",
            {"phone_number": "+233241234567", "code": code},
            format="json",
        )

        self.assertEqual(requested.status_code, 202)
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.data["role"], "buyer")
        self.assertTrue(verified.data["access"])
        self.assertTrue(verified.data["refresh"])

    @override_settings(
        ORDER_SMS_BACKEND="accounts.sms.HubtelSMSBackend",
        HUBTEL_SMS_CLIENT_ID="",
        HUBTEL_SMS_CLIENT_SECRET="",
        HUBTEL_SMS_SENDER_ID="",
        HUBTEL_SMS_BASE_URL="https://sms.hubtel.com",
        HUBTEL_SMS_TIMEOUT=10,
    )
    def test_missing_hubtel_configuration_returns_service_unavailable(self):
        with self.assertLogs("accounts.views", level="ERROR"):
            response = self._request_code()

        self.assertEqual(response.status_code, 503)
        digest = salted_hmac(
            "eatery.otp.phone",
            "+233241234567",
        ).hexdigest()
        challenge = OTPChallenge.objects.get(phone_digest=digest)
        self.assertEqual(challenge.code_hash, "")
        self.assertLessEqual(challenge.expires_at, timezone.now())

    def test_incorrect_codes_are_limited(self):
        with patch("accounts.sms.ConsoleSMSBackend.send") as send_sms:
            self._request_code()
        issued_code = re.search(r"\b\d{6}\b", send_sms.call_args.args[1]).group()
        payload = {
            "phone_number": "+233241234567",
            "code": "000000" if issued_code != "000000" else "000001",
        }

        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/auth/otp/verify/",
                    payload,
                    format="json",
                ).status_code,
                401,
            )

        self.assertEqual(
            self.client.post(
                "/api/auth/otp/verify/",
                payload,
                format="json",
            ).status_code,
            429,
        )

    def test_expired_code_is_rejected(self):
        with patch("accounts.sms.ConsoleSMSBackend.send") as send_sms:
            self._request_code()
        code = re.search(r"\b\d{6}\b", send_sms.call_args.args[1]).group()
        digest = salted_hmac(
            "eatery.otp.phone",
            "+233241234567",
        ).hexdigest()
        OTPChallenge.objects.filter(phone_digest=digest).update(
            expires_at=timezone.now()
        )

        response = self.client.post(
            "/api/auth/otp/verify/",
            {"phone_number": "+233241234567", "code": code},
            format="json",
        )

        self.assertEqual(response.status_code, 401)
