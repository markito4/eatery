from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import PhoneAccount
from menu.models import Category, FoodItem

from .models import Cart, CartItem, Order, OrderItem


class CartAndCheckoutAPITests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(username="buyer", password="unused")
        PhoneAccount.objects.create(
            user=self.buyer,
            phone_number="+233241234567",
            role=PhoneAccount.Role.BUYER,
        )
        self.other_buyer = User.objects.create_user(
            username="other-buyer",
            password="unused",
        )
        PhoneAccount.objects.create(
            user=self.other_buyer,
            phone_number="+233551234567",
            role=PhoneAccount.Role.BUYER,
        )
        self.vendor = User.objects.create_user(username="vendor", password="unused")
        PhoneAccount.objects.create(
            user=self.vendor,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        self.category = Category.objects.create(name="Rice Dishes")
        self.food = FoodItem.objects.create(
            name="Jollof Rice",
            description="Served with chicken",
            category=self.category,
            price="45.00",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.buyer)

    def test_buyer_can_add_update_and_remove_cart_items(self):
        added = self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id, "quantity": 2},
            format="json",
        )
        repeated = self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id},
            format="json",
        )

        self.assertEqual(added.status_code, 200)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(repeated.data["item_count"], 3)
        self.assertEqual(repeated.data["subtotal"], "135.00")
        cart_item_id = repeated.data["items"][0]["id"]

        updated = self.client.patch(
            f"/api/cart/items/{cart_item_id}/",
            {"quantity": 4},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["subtotal"], "180.00")

        removed = self.client.delete(f"/api/cart/items/{cart_item_id}/")
        self.assertEqual(removed.status_code, 204)
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])

    def test_unavailable_food_cannot_be_added(self):
        self.food.is_available = False
        self.food.save(update_fields=("is_available",))

        response = self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Cart.objects.filter(user=self.buyer).exists())

    def test_cart_quantity_cannot_exceed_limit(self):
        added = self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id, "quantity": 99},
            format="json",
        )
        overflow = self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id},
            format="json",
        )

        self.assertEqual(added.status_code, 200)
        self.assertEqual(overflow.status_code, 400)
        self.assertEqual(CartItem.objects.get(cart__user=self.buyer).quantity, 99)

    def test_checkout_creates_pending_order_snapshots_and_clears_cart(self):
        self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id, "quantity": 2},
            format="json",
        )
        self.food.price = "50.00"
        self.food.save(update_fields=("price",))

        response = self.client.post(
            "/api/orders/checkout/",
            {"total": "0.01"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(user=self.buyer)
        order_item = OrderItem.objects.get(order=order)
        self.assertEqual(response.data["status"], Order.Status.PENDING)
        self.assertEqual(response.data["total"], "100.00")
        self.assertEqual(order_item.name, "Jollof Rice")
        self.assertEqual(order_item.unit_price, Decimal("50.00"))
        self.assertFalse(CartItem.objects.filter(cart__user=self.buyer).exists())
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])

        self.food.delete()
        order_item.refresh_from_db()
        self.assertIsNone(order_item.food_item)
        self.assertEqual(order_item.name, "Jollof Rice")
        self.assertEqual(order_item.unit_price, Decimal("50.00"))

    def test_checkout_sends_confirmation_sms_to_opted_in_buyer(self):
        self.buyer.phone_account.sms_order_updates_enabled = True
        self.buyer.phone_account.save(update_fields=("sms_order_updates_enabled",))
        self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id, "quantity": 1},
            format="json",
        )
        sms_backend = Mock()

        with patch(
            "notifications.services.import_string",
            return_value=lambda: sms_backend,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post("/api/orders/checkout/", {}, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            sms_backend.send.call_args.args[0],
            "+233241234567",
        )
        self.assertIn("pickup order", sms_backend.send.call_args.args[1])

    def test_checkout_rejects_empty_or_unavailable_cart_without_losing_items(self):
        empty_response = self.client.post(
            "/api/orders/checkout/",
            {},
            format="json",
        )
        self.assertEqual(empty_response.status_code, 400)

        self.client.post(
            "/api/cart/items/",
            {"food_item_id": self.food.id},
            format="json",
        )
        self.food.is_available = False
        self.food.save(update_fields=("is_available",))
        unavailable_response = self.client.post(
            "/api/orders/checkout/",
            {},
            format="json",
        )

        self.assertEqual(unavailable_response.status_code, 400)
        self.assertTrue(CartItem.objects.filter(cart__user=self.buyer).exists())
        self.assertFalse(Order.objects.filter(user=self.buyer).exists())

    def test_buyers_cannot_access_another_buyers_cart_item(self):
        other_cart = Cart.objects.create(user=self.other_buyer)
        other_item = CartItem.objects.create(
            cart=other_cart,
            food_item=self.food,
        )

        response = self.client.patch(
            f"/api/cart/items/{other_item.id}/",
            {"quantity": 3},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        other_item.refresh_from_db()
        self.assertEqual(other_item.quantity, 1)

    def test_vendor_cannot_access_buyer_cart_or_checkout(self):
        self.client.force_authenticate(self.vendor)

        cart_response = self.client.get("/api/cart/")
        checkout_response = self.client.post(
            "/api/orders/checkout/",
            {},
            format="json",
        )

        self.assertEqual(cart_response.status_code, 403)
        self.assertEqual(checkout_response.status_code, 403)
        self.assertFalse(Cart.objects.exists())

    def test_buyer_can_view_and_cancel_only_their_pending_orders(self):
        own_order = Order.objects.create(
            user=self.buyer,
            total="45.00",
            status=Order.Status.PENDING,
        )
        other_order = Order.objects.create(
            user=self.other_buyer,
            total="60.00",
            status=Order.Status.PENDING,
        )

        own = self.client.get("/api/orders/my/")
        detail = self.client.get(f"/api/orders/my/{own_order.id}/")
        foreign = self.client.get(f"/api/orders/my/{other_order.id}/")
        cancelled = self.client.post(
            f"/api/orders/my/{own_order.id}/",
            {},
            format="json",
        )

        self.assertEqual(own.status_code, 200)
        self.assertEqual([item["id"] for item in own.data], [own_order.id])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(cancelled.status_code, 200)
        own_order.refresh_from_db()
        self.assertEqual(own_order.status, Order.Status.CANCELLED)

        second_cancel = self.client.post(
            f"/api/orders/my/{own_order.id}/",
            {},
            format="json",
        )
        self.assertEqual(second_cancel.status_code, 400)

    def test_vendor_can_manage_statuses_and_view_summary(self):
        order = Order.objects.create(
            user=self.buyer,
            total="45.00",
            status=Order.Status.PENDING,
        )
        completed = Order.objects.create(
            user=self.buyer,
            total="30.00",
            status=Order.Status.COMPLETED,
        )
        self.client.force_authenticate(self.vendor)

        accepted = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "accepted"},
            format="json",
        )
        preparing = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "preparing"},
            format="json",
        )
        ready = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "ready"},
            format="json",
        )
        finished = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "completed"},
            format="json",
        )
        invalid = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "accepted"},
            format="json",
        )
        summary = self.client.get("/api/orders/vendor/summary/")
        vendor_list = self.client.get("/api/orders/vendor/?status=pending")

        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(preparing.status_code, 200)
        self.assertEqual(ready.status_code, 200)
        self.assertEqual(finished.status_code, 200)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["completed_orders"], 2)
        self.assertEqual(summary.data["new_orders"], 0)
        self.assertEqual(summary.data["total_sales"], "75.00")
        self.assertEqual(vendor_list.status_code, 200)
        self.assertEqual(vendor_list.data, [])

    def test_vendor_can_reject_and_buyer_cannot_change_vendor_status(self):
        order = Order.objects.create(
            user=self.buyer,
            total="45.00",
            status=Order.Status.PENDING,
        )
        self.client.force_authenticate(self.vendor)
        rejected = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "rejected"},
            format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REJECTED)

        self.client.force_authenticate(self.buyer)
        buyer_action = self.client.patch(
            f"/api/orders/vendor/{order.id}/status/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(buyer_action.status_code, 403)

    def test_ready_status_sends_sms_to_opted_in_buyer(self):
        self.buyer.phone_account.sms_order_updates_enabled = True
        self.buyer.phone_account.save(update_fields=("sms_order_updates_enabled",))
        order = Order.objects.create(
            user=self.buyer,
            total="45.00",
            status=Order.Status.PREPARING,
        )
        self.client.force_authenticate(self.vendor)
        sms_backend = Mock()

        with patch(
            "notifications.services.import_string",
            return_value=lambda: sms_backend,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.patch(
                    f"/api/orders/vendor/{order.id}/status/",
                    {"status": "ready"},
                    format="json",
                )

        self.assertEqual(response.status_code, 200)
        sms_backend.send.assert_called_once_with(
            "+233241234567",
            f"Your pickup order #{order.pk} is ready for collection.",
        )
