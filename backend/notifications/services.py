import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils.module_loading import import_string

from accounts.models import PhoneAccount
from accounts.sms import SMSDeliveryError

from .models import Notification

logger = logging.getLogger(__name__)


def _send_order_sms(user_id, notification_type, body):
    account = PhoneAccount.objects.filter(
        user_id=user_id,
        role=PhoneAccount.Role.BUYER,
        sms_order_updates_enabled=True,
    ).first()
    if account is None:
        return

    try:
        backend = import_string(settings.ORDER_SMS_BACKEND)()
        backend.send(account.phone_number, body)
    except SMSDeliveryError:
        logger.exception(
            "Order SMS delivery failed",
            extra={
                "user_id": user_id,
                "notification_type": notification_type,
            },
        )


def emit_notification(
    user,
    notification_type,
    title,
    body,
    link="",
    email=True,
    sms=False,
):
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        body=body,
        link=link,
    )
    if email and user.email:
        send_mail(
            subject=title,
            message=body,
            from_email=None,
            recipient_list=[user.email],
            fail_silently=True,
        )
    if sms:
        transaction.on_commit(
            lambda: _send_order_sms(user.pk, notification_type, body)
        )
    return notification
