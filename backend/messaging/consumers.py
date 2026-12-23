from urllib.parse import parse_qs

from asgiref.sync import sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from rest_framework_simplejwt.authentication import JWTAuthentication


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        token = parse_qs(self.scope["query_string"].decode()).get("token", [""])[0]
        if not token:
            await self.close(code=4401)
            return

        try:
            validated = JWTAuthentication().get_validated_token(token)
            user = await sync_to_async(
                JWTAuthentication().get_user
            )(validated)
        except Exception:
            await self.close(code=4403)
            return
        if user is None or isinstance(user, AnonymousUser):
            await self.close(code=4403)
            return

        self.user = user
        self.conversation_id = int(self.scope["url_route"]["kwargs"]["conversation_id"])
        allowed = await self._conversation_allowed()
        if not allowed:
            await self.close(code=4404)
            return

        self.room_group_name = f"conversation_{self.conversation_id}"
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name,
        )
        await self.accept()

    async def disconnect(self, _code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(
                self.room_group_name,
                self.channel_name,
            )

    async def receive_json(self, content, **kwargs):
        body = content.get("body")
        if not isinstance(body, str) or not body.strip():
            await self.send_json(
                {"type": "error", "detail": "Message text is required."}
            )
            return
        body = body.strip()
        if len(body) > 2000:
            await self.send_json(
                {"type": "error", "detail": "Message text is too long."}
            )
            return

        message = await self._create_message(body)
        if message is None:
            await self.send_json(
                {"type": "error", "detail": "Conversation is no longer available."}
            )
            return
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat.message",
                "message": message,
            },
        )

    async def chat_message(self, event):
        await self.send_json(
            {
                "type": "message",
                "message": event["message"],
            }
        )

    @sync_to_async
    def _conversation_allowed(self):
        from .models import Conversation
        from accounts.models import PhoneAccount

        account = PhoneAccount.objects.filter(user=self.user).first()
        if account is None:
            return False
        if account.role == PhoneAccount.Role.BUYER:
            return Conversation.objects.filter(
                pk=self.conversation_id,
                buyer=self.user,
            ).exists()
        return Conversation.objects.filter(
            pk=self.conversation_id,
            vendor=self.user,
        ).exists()

    @sync_to_async
    def _create_message(self, body):
        from .models import Conversation, Message

        conversation = Conversation.objects.filter(pk=self.conversation_id).first()
        if conversation is None:
            return None
        if self.user.pk not in (conversation.buyer_id, conversation.vendor_id):
            return None
        message = Message.objects.create(
            conversation=conversation,
            sender=self.user,
            body=body,
        )
        conversation.updated_at = timezone.now()
        conversation.save(update_fields=("updated_at",))
        return {
            "id": message.pk,
            "sender_id": self.user.pk,
            "body": message.body,
            "created_at": message.created_at.isoformat(),
            "read_at": None,
        }
