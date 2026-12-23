from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import PhoneAccount
from django.contrib.auth.models import User

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer
from notifications.models import Notification
from notifications.services import emit_notification


class IsBuyerOrVendor(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and PhoneAccount.objects.filter(
            user=request.user,
        ).exists()


class SendMessageSerializer(serializers.Serializer):
    body = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)


def _user_role(user):
    account = PhoneAccount.objects.filter(user=user).first()
    return account.role if account else None


def _conversation_for_user(user, conversation_id):
    return get_object_or_404(
        Conversation.objects.prefetch_related("messages"),
        Q(buyer=user) | Q(vendor=user),
        pk=conversation_id,
    )


class ConversationListView(APIView):
    permission_classes = [IsAuthenticated, IsBuyerOrVendor]

    def get(self, request):
        conversations = (
            Conversation.objects.filter(
                Q(buyer=request.user) | Q(vendor=request.user)
            )
            .select_related("buyer", "vendor")
            .prefetch_related("messages")
            .order_by("-updated_at")
        )
        return Response(
            ConversationSerializer(
                conversations,
                many=True,
                context={"request": request},
            ).data
        )

    def post(self, request):
        role = _user_role(request.user)
        if role == PhoneAccount.Role.BUYER:
            vendor = PhoneAccount.objects.filter(
                role=PhoneAccount.Role.VENDOR
            ).select_related("user").first()
            if vendor is None:
                return Response(
                    {"detail": "The eatery vendor is not available."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            buyer = request.user
            vendor_user = vendor.user
        elif role == PhoneAccount.Role.VENDOR:
            buyer_id = request.data.get("buyer_id")
            buyer = get_object_or_404(
                User.objects.filter(phone_account__role=PhoneAccount.Role.BUYER),
                pk=buyer_id,
            )
            vendor_user = request.user
        else:
            return Response(
                {"detail": "This account cannot start a conversation."},
                status=status.HTTP_403_FORBIDDEN,
            )

        conversation, _ = Conversation.objects.get_or_create(
            buyer=buyer,
            vendor=vendor_user,
        )
        return Response(
            ConversationSerializer(
                conversation,
                context={"request": request},
            ).data,
            status=status.HTTP_200_OK,
        )


class ConversationMessageListView(APIView):
    permission_classes = [IsAuthenticated, IsBuyerOrVendor]

    def get(self, request, conversation_id):
        conversation = _conversation_for_user(request.user, conversation_id)
        messages = conversation.messages.select_related("sender").all()
        return Response(
            MessageSerializer(messages, many=True).data
        )

    @transaction.atomic
    def post(self, request, conversation_id):
        conversation = _conversation_for_user(request.user, conversation_id)
        input_serializer = SendMessageSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        message = Message.objects.create(
            conversation=conversation,
            sender=request.user,
            body=input_serializer.validated_data["body"],
        )
        conversation.updated_at = timezone.now()
        conversation.save(update_fields=("updated_at",))
        async_to_sync(get_channel_layer().group_send)(
            f"conversation_{conversation.pk}",
            {
                "type": "chat.message",
                "message": {
                    "id": message.pk,
                    "sender_id": message.sender_id,
                    "body": message.body,
                    "created_at": message.created_at.isoformat(),
                    "read_at": None,
                },
            },
        )
        recipient = (
            conversation.vendor
            if message.sender_id == conversation.buyer_id
            else conversation.buyer
        )
        sender_name = (
            message.sender.get_full_name().strip()
            or message.sender.username
        )
        emit_notification(
            recipient,
            Notification.Type.MESSAGE_NEW,
            f"New message from {sender_name}",
            message.body[:500],
            "/#/vendor/messages"
            if recipient.phone_account.role == PhoneAccount.Role.VENDOR
            else "/#/buyer/messages",
        )
        return Response(
            MessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationReadView(APIView):
    permission_classes = [IsAuthenticated, IsBuyerOrVendor]

    def post(self, request, conversation_id):
        conversation = _conversation_for_user(request.user, conversation_id)
        conversation.messages.filter(
            read_at__isnull=True,
        ).exclude(sender=request.user).update(read_at=timezone.now())
        return Response({"detail": "Conversation marked as read."})
