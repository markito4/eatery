from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import PhoneAccount
from orders.models import Order

from .models import Notification
from .services import emit_notification


class NotificationAPITests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(
            username="buyer",
            password="unused",
            email="buyer@example.com",
        )
        PhoneAccount.objects.create(
            user=self.buyer,
            phone_number="+233241234567",
            role=PhoneAccount.Role.BUYER,
        )
        self.vendor = User.objects.create_user(
            username="vendor",
            password="unused",
            email="vendor@example.com",
        )
        PhoneAccount.objects.create(
            user=self.vendor,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)

    def test_notification_list_unread_and_read_all(self):
        first = emit_notification(
            self.buyer,
            Notification.Type.ORDER_ACCEPTED,
            "Order accepted",
            "Your order was accepted.",
            "/#/buyer/orders",
            email=False,
        )
        emit_notification(
            self.buyer,
            Notification.Type.ORDER_READY,
            "Order ready",
            "Your order is ready.",
            "/#/buyer/orders",
            email=False,
        )

        listed = self.buyer_client.get("/api/notifications/")
        unread = self.buyer_client.get("/api/notifications/unread-count/")
        marked = self.buyer_client.post(
            f"/api/notifications/{first.id}/read/",
            {},
            format="json",
        )
        unread_after = self.buyer_client.get(
            "/api/notifications/unread-count/"
        )
        read_all = self.buyer_client.post(
            "/api/notifications/read-all/",
            {},
            format="json",
        )

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 2)
        self.assertEqual(unread.data["unread_count"], 2)
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(unread_after.data["unread_count"], 1)
        self.assertEqual(read_all.status_code, 200)
        self.assertEqual(
            self.buyer_client.get(
                "/api/notifications/unread-count/"
            ).data["unread_count"],
            0,
        )

    def test_users_cannot_read_another_users_notification(self):
        notification = emit_notification(
            self.vendor,
            Notification.Type.ORDER_NEW,
            "New order",
            "A buyer placed an order.",
            email=False,
        )

        response = self.buyer_client.post(
            f"/api/notifications/{notification.id}/read/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_order_sms_is_sent_after_commit_only_for_opted_in_buyers(self):
        self.buyer.phone_account.sms_order_updates_enabled = True
        self.buyer.phone_account.save(update_fields=("sms_order_updates_enabled",))
        sms_backend = Mock()

        with patch(
            "notifications.services.import_string",
            return_value=lambda: sms_backend,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                emit_notification(
                    self.buyer,
                    Notification.Type.ORDER_CONFIRMED,
                    "Order confirmed",
                    "Order #1 confirmed.",
                    email=False,
                    sms=True,
                )

        sms_backend.send.assert_called_once_with(
            "+233241234567",
            "Order #1 confirmed.",
        )

    def test_order_sms_is_not_sent_without_buyer_opt_in(self):
        with patch("notifications.services.import_string") as import_string:
            with self.captureOnCommitCallbacks(execute=True):
                emit_notification(
                    self.buyer,
                    Notification.Type.ORDER_CONFIRMED,
                    "Order confirmed",
                    "Order #1 confirmed.",
                    email=False,
                    sms=True,
                )

        import_string.assert_not_called()

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_checkout_emits_vendor_notification_and_email(self):
        client = APIClient()
        client.force_authenticate(self.buyer)
        category_response = client.post(
            "/api/menu/categories/",
            {"name": "Buyer should not create"},
            format="json",
        )
        self.assertEqual(category_response.status_code, 403)

        from menu.models import Category, FoodItem

        category = Category.objects.create(name="Rice")
        food = FoodItem.objects.create(
            name="Jollof",
            category=category,
            price="45.00",
        )
        client.post(
            "/api/cart/items/",
            {"food_item_id": food.id, "quantity": 1},
            format="json",
        )
        checkout = client.post(
            "/api/orders/checkout/",
            {},
            format="json",
        )

        self.assertEqual(checkout.status_code, 201)
        self.assertTrue(
            Notification.objects.filter(
                user=self.vendor,
                notification_type=Notification.Type.ORDER_NEW,
            ).exists()
        )
        self.assertTrue(
            any(
                "New order" in email.subject
                for email in mail.outbox
            )
        )
