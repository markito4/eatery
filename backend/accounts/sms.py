import base64
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class SMSDeliveryError(Exception):
    pass


class ConsoleSMSBackend:
    def send(
        self,
        phone_number: str,
        message: str,
        *,
        sms_type: str | None = None,
    ) -> None:
        if not settings.DEBUG:
            raise ImproperlyConfigured(
                "The console SMS backend must not be used when DEBUG is false."
            )
        print(f"Development SMS to {phone_number}: {message}")


class MnotifyWithConsoleSMSBackend:
    def send(
        self,
        phone_number: str,
        message: str,
        *,
        sms_type: str | None = None,
    ) -> None:
        try:
            MnotifySMSBackend().send(
                phone_number,
                message,
                sms_type=sms_type,
            )
        except SMSDeliveryError:
            if not settings.DEBUG:
                raise
            print("MNotify SMS failed; using development-only console fallback.")
            ConsoleSMSBackend().send(phone_number, message, sms_type=sms_type)
            return

        if settings.DEBUG:
            ConsoleSMSBackend().send(phone_number, message, sms_type=sms_type)


class HubtelSMSBackend:
    def __init__(self) -> None:
        self.client_id = settings.HUBTEL_SMS_CLIENT_ID
        self.client_secret = settings.HUBTEL_SMS_CLIENT_SECRET
        self.sender_id = settings.HUBTEL_SMS_SENDER_ID
        self.base_url = settings.HUBTEL_SMS_BASE_URL.rstrip("/")
        self.timeout = settings.HUBTEL_SMS_TIMEOUT

        missing = [
            setting
            for setting, value in (
                ("HUBTEL_SMS_CLIENT_ID", self.client_id),
                ("HUBTEL_SMS_CLIENT_SECRET", self.client_secret),
                ("HUBTEL_SMS_SENDER_ID", self.sender_id),
            )
            if not value
        ]
        if missing:
            raise SMSDeliveryError(
                "Configure Hubtel SMS settings: " + ", ".join(missing)
            )
        if len(self.sender_id) > 11:
            raise SMSDeliveryError(
                "HUBTEL_SMS_SENDER_ID must be 11 characters or fewer."
            )

    def send(
        self,
        phone_number: str,
        message: str,
        *,
        sms_type: str | None = None,
    ) -> None:
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone_number):
            raise SMSDeliveryError("The SMS destination number is invalid.")

        credentials = base64.b64encode(
            f"{self.client_id}:{self.client_secret}".encode("utf-8")
        ).decode("ascii")
        payload = json.dumps(
            {
                "From": self.sender_id,
                "To": phone_number[1:],
                "Content": message,
            }
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/v1/messages/send",
            data=payload,
            headers={
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise SMSDeliveryError(
                f"Hubtel rejected the SMS request (HTTP {error.code})."
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SMSDeliveryError(
                "Hubtel could not be reached to send the SMS."
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise SMSDeliveryError(
                "Hubtel returned an invalid SMS response."
            ) from error

        if not isinstance(result, dict) or type(result.get("status")) is not int:
            raise SMSDeliveryError("Hubtel returned an invalid SMS response.")
        if result["status"] != 0:
            description = result.get("statusDescription")
            if not isinstance(description, str) or not description:
                description = "Hubtel did not accept the SMS request."
            raise SMSDeliveryError(description)


class MnotifySMSBackend:
    def __init__(self) -> None:
        self.api_key = settings.MNOTIFY_API_KEY
        self.sender_id = settings.MNOTIFY_SENDER_ID
        self.base_url = settings.MNOTIFY_BASE_URL.rstrip("/")
        self.timeout = settings.MNOTIFY_TIMEOUT

        missing = [
            setting
            for setting, value in (
                ("MNOTIFY_API_KEY", self.api_key),
                ("MNOTIFY_SENDER_ID", self.sender_id),
            )
            if not value
        ]
        if missing:
            raise SMSDeliveryError(
                "Configure MNotify SMS settings: " + ", ".join(missing)
            )
        if len(self.sender_id) > 11:
            raise SMSDeliveryError(
                "MNOTIFY_SENDER_ID must be 11 characters or fewer."
            )

    def send(
        self,
        phone_number: str,
        message: str,
        *,
        sms_type: str | None = None,
    ) -> None:
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone_number):
            raise SMSDeliveryError("The SMS destination number is invalid.")
        if sms_type not in (None, "otp"):
            raise SMSDeliveryError("The MNotify SMS type is invalid.")

        recipient = phone_number[1:]
        if recipient.startswith("233"):
            recipient = f"0{recipient[3:]}"
        payload = {
            "recipient": [recipient],
            "sender": self.sender_id,
            "message": message,
            "is_schedule": False,
            "schedule_date": "",
        }
        if sms_type is not None:
            payload["sms_type"] = sms_type

        request = Request(
            f"{self.base_url}/api/sms/quick?{urlencode({'key': self.api_key})}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise SMSDeliveryError(
                f"MNotify rejected the SMS request (HTTP {error.code})."
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SMSDeliveryError(
                "MNotify could not be reached to send the SMS."
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise SMSDeliveryError(
                "MNotify returned an invalid SMS response."
            ) from error

        if not isinstance(result, dict) or result.get("status") != "success":
            description = result.get("message") if isinstance(result, dict) else None
            if not isinstance(description, str) or not description:
                description = "MNotify did not accept the SMS request."
            raise SMSDeliveryError(description)
