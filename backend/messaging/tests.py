from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import PhoneAccount

from .models import Conversation, Message


class MessagingAPITests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user(
            username="buyer",
            password="unused",
            first_name="Ama",
        )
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
        self.vendor = User.objects.create_user(
            username="vendor",
            password="unused",
            first_name="Eatery",
        )
        PhoneAccount.objects.create(
            user=self.vendor,
            phone_number="+233201234567",
            role=PhoneAccount.Role.VENDOR,
        )
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.vendor_client = APIClient()
        self.vendor_client.force_authenticate(self.vendor)

    def test_buyer_starts_single_vendor_conversation_and_sends_message(self):
        created = self.buyer_client.post(
            "/api/conversations/",
            {},
            format="json",
        )
        self.assertEqual(created.status_code, 200)
        conversation_id = created.data["id"]

        sent = self.buyer_client.post(
            f"/api/conversations/{conversation_id}/messages/",
            {"body": "How long until my order is ready?"},
            format="json",
        )
        self.assertEqual(sent.status_code, 201)
        self.assertEqual(sent.data["sender_id"], self.buyer.id)
        self.assertEqual(
            Conversation.objects.filter(
                buyer=self.buyer,
                vendor=self.vendor,
            ).count(),
            1,
        )

    def test_vendor_can_list_conversations_and_message_buyer(self):
        conversation = Conversation.objects.create(
            buyer=self.buyer,
            vendor=self.vendor,
        )
        Message.objects.create(
            conversation=conversation,
            sender=self.buyer,
            body="I have placed an order.",
        )

        listed = self.vendor_client.get("/api/conversations/")
        sent = self.vendor_client.post(
            f"/api/conversations/{conversation.id}/messages/",
            {"body": "Your order is being prepared."},
            format="json",
        )

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data[0]["buyer_name"], "Ama")
        self.assertEqual(listed.data[0]["unread_count"], 1)
        self.assertEqual(sent.status_code, 201)

    def test_unread_counts_and_mark_read(self):
        conversation = Conversation.objects.create(
            buyer=self.buyer,
            vendor=self.vendor,
        )
        Message.objects.create(
            conversation=conversation,
            sender=self.buyer,
            body="Hello vendor",
        )

        vendor_list = self.vendor_client.get("/api/conversations/")
        self.assertEqual(vendor_list.data[0]["unread_count"], 1)
        read = self.vendor_client.post(
            f"/api/conversations/{conversation.id}/read/",
            {},
            format="json",
        )
        vendor_list_after = self.vendor_client.get("/api/conversations/")

        self.assertEqual(read.status_code, 200)
        self.assertEqual(vendor_list_after.data[0]["unread_count"], 0)

    def test_users_cannot_open_another_conversation(self):
        other_conversation = Conversation.objects.create(
            buyer=self.other_buyer,
            vendor=self.vendor,
        )

        response = self.buyer_client.get(
            f"/api/conversations/{other_conversation.id}/messages/"
        )

        self.assertEqual(response.status_code, 404)

    def test_message_validation_rejects_blank_and_overlong_text(self):
        conversation = Conversation.objects.create(
            buyer=self.buyer,
            vendor=self.vendor,
        )
        blank = self.buyer_client.post(
            f"/api/conversations/{conversation.id}/messages/",
            {"body": "   "},
            format="json",
        )
        overlong = self.buyer_client.post(
            f"/api/conversations/{conversation.id}/messages/",
            {"body": "x" * 2001},
            format="json",
        )

        self.assertEqual(blank.status_code, 400)
        self.assertEqual(overlong.status_code, 400)
