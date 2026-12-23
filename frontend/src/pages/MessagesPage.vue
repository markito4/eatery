<template>
  <q-page class="messages-page">
    <div class="messages-shell">
      <aside class="conversation-list" :class="{ 'mobile-hidden': selectedConversation }">
        <div class="inbox-heading">
          <div>
            <p class="eyebrow">MESSAGES</p>
            <h1>Conversations</h1>
          </div>
        </div>
        <div v-if="loadingConversations" class="inbox-state">
          <q-spinner-dots size="34px" color="primary" />
        </div>
        <div v-else-if="conversations.length === 0" class="inbox-state">
          <q-icon name="chat_bubble_outline" size="31px" />
          <p>No conversations yet</p>
        </div>
        <button
          v-for="conversation in conversations"
          :key="conversation.id"
          class="conversation-row"
          :class="{ active: selectedConversation?.id === conversation.id }"
          type="button"
          @click="selectConversation(conversation)"
        >
          <div class="conversation-avatar">
            {{ conversationInitial(conversation) }}
          </div>
          <div class="conversation-copy">
            <div class="conversation-name-row">
              <strong>{{ conversationName(conversation) }}</strong>
              <small v-if="conversation.last_message">
                {{ formatTime(conversation.last_message.created_at) }}
              </small>
            </div>
            <div class="conversation-preview-row">
              <span>{{ conversation.last_message?.body || 'Start a conversation' }}</span>
              <q-badge v-if="conversation.unread_count" color="primary" text-color="white">
                {{ conversation.unread_count }}
              </q-badge>
            </div>
          </div>
        </button>
      </aside>

      <section class="chat-panel" :class="{ 'mobile-hidden': !selectedConversation }">
        <div v-if="!selectedConversation" class="chat-empty">
          <div class="chat-empty-icon"><q-icon name="forum" /></div>
          <h2>Select a conversation</h2>
          <p>Choose a conversation from the list to view and send messages.</p>
        </div>
        <template v-else>
          <header class="chat-header">
            <q-btn
              class="mobile-back"
              flat
              round
              icon="arrow_back"
              aria-label="Back to conversations"
              @click="closeConversation"
            />
            <div class="chat-avatar">{{ conversationInitial(selectedConversation) }}</div>
            <div>
              <strong>{{ conversationName(selectedConversation) }}</strong>
              <small>Available by message</small>
            </div>
          </header>

          <div ref="messageList" class="message-list" aria-live="polite">
            <div v-if="loadingMessages" class="message-loading">
              <q-spinner-dots size="34px" color="primary" />
            </div>
            <div v-else-if="messages.length === 0" class="chat-empty compact">
              <q-icon name="chat" size="35px" />
              <h2>Say hello</h2>
              <p>This conversation is ready for its first message.</p>
            </div>
            <div
              v-for="message in messages"
              v-else
              :key="message.id"
              class="message-row"
              :class="{ mine: message.sender_id === accountId }"
            >
              <div class="message-bubble">
                <p>{{ message.body }}</p>
                <small>{{ formatTime(message.created_at) }}</small>
              </div>
            </div>
          </div>

          <form class="message-form" @submit.prevent="sendChatMessage">
            <q-input
              v-model="draft"
              outlined
              dense
              autogrow
              maxlength="2000"
              placeholder="Write a message..."
              aria-label="Message text"
            />
            <q-btn
              round
              color="primary"
              icon="send"
              type="submit"
              aria-label="Send message"
              :loading="sending"
              :disable="sending || draft.trim().length === 0"
            />
          </form>
        </template>
      </section>
    </div>
  </q-page>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { useQuasar } from 'quasar';
import { useRouter } from 'vue-router';

import {
  clearSession,
  SessionExpiredError,
  type CurrentAccount,
} from '@/services/auth';
import {
  ensureBuyerConversation,
  fetchConversations,
  fetchMessages,
  markConversationRead,
  sendMessage,
  type ChatMessage,
  type Conversation,
} from '@/services/messaging';

const props = defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const conversations = ref<Conversation[]>([]);
const selectedConversation = ref<Conversation | null>(null);
const messages = ref<ChatMessage[]>([]);
const loadingConversations = ref(true);
const loadingMessages = ref(false);
const sending = ref(false);
const draft = ref('');
const messageList = ref<HTMLElement | null>(null);
let socket: WebSocket | null = null;

const accountId = computed(() => {
  return props.account.id;
});

async function handleError(reason: unknown, fallback: string) {
  if (reason instanceof SessionExpiredError) {
    clearSession();
    await router.replace({ name: 'login' });
    return;
  }
  $q.notify({
    type: 'negative',
    message: reason instanceof Error ? reason.message : fallback,
    position: 'top',
  });
}

function conversationName(conversation: Conversation) {
  return props.account.role === 'buyer'
    ? conversation.vendor_name
    : conversation.buyer_name;
}

function conversationInitial(conversation: Conversation) {
  const name = conversationName(conversation);
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('');
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat('en-GH', {
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value));
}

async function scrollToLatest() {
  await nextTick();
  if (messageList.value) {
    messageList.value.scrollTop = messageList.value.scrollHeight;
  }
}

function closeSocket() {
  if (socket) {
    socket.close();
    socket = null;
  }
}

function openSocket(conversationId: number) {
  closeSocket();
  const token = sessionStorage.getItem('eatery_access');
  if (!token) return;
  const apiBase = (
    import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api'
  ).replace(/\/+$/, '');
  const wsBase = apiBase
    .replace(/^http:/, 'ws:')
    .replace(/^https:/, 'wss:')
    .replace(/\/api$/, '');
  socket = new WebSocket(
    `${wsBase}/ws/conversations/${conversationId}/?token=${encodeURIComponent(token)}`,
  );
  socket.onmessage = (event) => {
    const payload = JSON.parse(event.data) as
      | { type: 'message'; message: ChatMessage }
      | { type: 'error'; detail: string };
    if (payload.type === 'error') {
      $q.notify({ type: 'negative', message: payload.detail, position: 'top' });
      return;
    }
    if (!messages.value.some((item) => item.id === payload.message.id)) {
      messages.value.push(payload.message);
      void scrollToLatest();
    }
  };
  socket.onerror = () => {
    $q.notify({
      type: 'warning',
      message: 'Real-time updates disconnected. Messages are still available by refresh.',
      position: 'top',
    });
  };
}

async function selectConversation(conversation: Conversation) {
  selectedConversation.value = conversation;
  loadingMessages.value = true;
  draft.value = '';
  try {
    messages.value = await fetchMessages(conversation.id);
    await markConversationRead(conversation.id);
    conversation.unread_count = 0;
    openSocket(conversation.id);
    await scrollToLatest();
  } catch (reason) {
    await handleError(reason, 'Messages could not be loaded.');
  } finally {
    loadingMessages.value = false;
  }
}

function closeConversation() {
  closeSocket();
  selectedConversation.value = null;
}

async function sendChatMessage() {
  if (!selectedConversation.value || draft.value.trim().length === 0) return;
  sending.value = true;
  const body = draft.value.trim();
  try {
    const message = await sendMessage(selectedConversation.value.id, body);
    draft.value = '';
    if (!messages.value.some((item) => item.id === message.id)) {
      messages.value.push(message);
      await scrollToLatest();
    }
  } catch (reason) {
    await handleError(reason, 'The message could not be sent.');
  } finally {
    sending.value = false;
  }
}

async function loadConversations() {
  loadingConversations.value = true;
  try {
    let list = await fetchConversations();
    if (props.account.role === 'buyer' && list.length === 0) {
      const conversation = await ensureBuyerConversation();
      list = [conversation];
    }
    conversations.value = list;
    const firstConversation = list[0];
    if (firstConversation) await selectConversation(firstConversation);
  } catch (reason) {
    await handleError(reason, 'Conversations could not be loaded.');
  } finally {
    loadingConversations.value = false;
  }
}

onMounted(loadConversations);
onBeforeUnmount(closeSocket);
</script>

<style scoped>
.messages-page { min-height: calc(100vh - 68px); background: #f5f6f2; }
.messages-shell { display: grid; grid-template-columns: 320px minmax(0, 1fr); width: 100%; height: calc(100vh - 68px); min-height: 560px; margin: 0 auto; background: #fff; border-left: 1px solid #e7ebe5; border-right: 1px solid #e7ebe5; }
.conversation-list { border-right: 1px solid #e7ebe5; background: #fbfcf9; overflow-y: auto; }
.inbox-heading { min-height: 82px; display: flex; align-items: center; padding: 18px; border-bottom: 1px solid #e7ebe5; }
.eyebrow { margin: 0 0 5px; color: #7d8b81; font-size: 10px; font-weight: 750; letter-spacing: 1.5px; }
.inbox-heading h1 { margin: 0; color: #304238; font-size: 21px; }
.inbox-state { display: flex; min-height: 160px; flex-direction: column; align-items: center; justify-content: center; color: #88958e; }
.inbox-state p { margin: 8px 0 0; font-size: 12px; }
.conversation-row { display: flex; width: 100%; align-items: center; gap: 11px; padding: 13px 14px; border: 0; border-bottom: 1px solid #edf0eb; background: transparent; color: inherit; text-align: left; cursor: pointer; }
.conversation-row:hover, .conversation-row.active { background: #edf3ee; }
.conversation-avatar, .chat-avatar { display: grid; flex: 0 0 auto; place-items: center; border-radius: 50%; background: #dfeadf; color: #286347; font-weight: 750; }
.conversation-avatar { width: 44px; height: 44px; }
.conversation-copy { min-width: 0; flex: 1; }
.conversation-name-row, .conversation-preview-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.conversation-name-row strong { overflow: hidden; color: #304238; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
.conversation-name-row small { flex: 0 0 auto; color: #98a198; font-size: 9px; }
.conversation-preview-row { margin-top: 5px; }
.conversation-preview-row span { overflow: hidden; color: #7d8981; font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }
.chat-panel { display: grid; grid-template-rows: 82px minmax(0, 1fr) 68px; min-width: 0; }
.chat-header { display: flex; align-items: center; gap: 11px; padding: 15px 18px; border-bottom: 1px solid #e7ebe5; }
.chat-header div:last-child { display: flex; flex-direction: column; gap: 3px; }
.chat-header strong { color: #304238; font-size: 14px; }
.chat-header small { color: #8b978f; font-size: 10px; }
.chat-avatar { width: 43px; height: 43px; }
.mobile-back { display: none; }
.message-list { overflow-y: auto; padding: 20px 22px; background: #f7f8f5; }
.message-loading { display: grid; height: 100%; place-items: center; }
.chat-empty { display: flex; min-height: 100%; flex-direction: column; align-items: center; justify-content: center; color: #87948d; text-align: center; }
.chat-empty.compact { min-height: 260px; }
.chat-empty-icon { display: grid; width: 56px; height: 56px; place-items: center; border-radius: 17px; background: #edf3ee; color: #286347; font-size: 28px; }
.chat-empty h2 { margin: 12px 0 5px; color: #304238; font-size: 17px; }
.chat-empty p { margin: 0; font-size: 12px; }
.message-row { display: flex; justify-content: flex-start; margin: 7px 0; }
.message-row.mine { justify-content: flex-end; }
.message-bubble { max-width: min(72%, 520px); padding: 10px 12px 7px; border: 1px solid #e3e8e1; border-radius: 13px 13px 13px 3px; background: #fff; color: #405047; }
.message-row.mine .message-bubble { border: 0; border-radius: 13px 13px 3px 13px; background: #286347; color: #fff; }
.message-bubble p { margin: 0 0 4px; font-size: 13px; line-height: 1.45; overflow-wrap: anywhere; }
.message-bubble small { display: block; color: #95a098; font-size: 9px; text-align: right; }
.message-row.mine .message-bubble small { color: #d6e4da; }
.message-form { display: grid; grid-template-columns: minmax(0, 1fr) 44px; align-items: center; gap: 10px; padding: 11px 16px; border-top: 1px solid #e7ebe5; background: #fff; }
@media (max-width: 700px) { .messages-shell { grid-template-columns: 1fr; height: calc(100vh - 68px); border: 0; } .conversation-list, .chat-panel { min-height: 0; } .mobile-hidden { display: none; } .chat-panel { grid-template-rows: 82px minmax(0, 1fr) 68px; } .mobile-back { display: inline-flex; } .conversation-list.mobile-hidden + .chat-panel.mobile-hidden { display: none; } .message-bubble { max-width: 82%; } }
</style>
