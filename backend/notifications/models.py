from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        ORDER_NEW = "order_new", "New order"
        ORDER_CONFIRMED = "order_confirmed", "Order confirmed"
        ORDER_ACCEPTED = "order_accepted", "Order accepted"
        ORDER_PREPARING = "order_preparing", "Order preparing"
        ORDER_READY = "order_ready", "Order ready"
        ORDER_COMPLETED = "order_completed", "Order completed"
        ORDER_REJECTED = "order_rejected", "Order rejected"
        ORDER_CANCELLED = "order_cancelled", "Order cancelled"
        MESSAGE_NEW = "message_new", "New message"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=24,
        choices=Type.choices,
    )
    title = models.CharField(max_length=160)
    body = models.CharField(max_length=500)
    link = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} -> {self.user}"
