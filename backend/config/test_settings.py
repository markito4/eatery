from .settings import *


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

OTP_SMS_BACKEND = "accounts.sms.ConsoleSMSBackend"
ORDER_SMS_BACKEND = "accounts.sms.ConsoleSMSBackend"
