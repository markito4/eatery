from rest_framework import serializers

from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.IntegerField(source="sender.pk", read_only=True)

    class Meta:
        model = Message
        fields = ("id", "sender_id", "body", "created_at", "read_at")


class ConversationSerializer(serializers.ModelSerializer):
    buyer_name = serializers.SerializerMethodField()
    vendor_name = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "buyer",
            "vendor",
            "buyer_name",
            "vendor_name",
            "unread_count",
            "last_message",
            "created_at",
            "updated_at",
        )

    def get_buyer_name(self, conversation):
        name = conversation.buyer.get_full_name().strip()
        return name or conversation.buyer.username

    def get_vendor_name(self, conversation):
        name = conversation.vendor.get_full_name().strip()
        return name or "Eatery Vendor"

    def get_unread_count(self, conversation):
        request = self.context.get("request")
        if request is None:
            return 0
        return conversation.messages.filter(
            read_at__isnull=True,
        ).exclude(sender=request.user).count()

    def get_last_message(self, conversation):
        message = conversation.messages.order_by("-created_at").first()
        return MessageSerializer(message).data if message else None
