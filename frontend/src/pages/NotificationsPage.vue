<template>
  <q-page class="notifications-page">
    <div class="notifications-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">UPDATES</p>
          <h1>Notifications</h1>
          <p class="page-subtitle">Important order and message updates for your account.</p>
        </div>
        <q-btn
          outline
          color="primary"
          icon="done_all"
          label="Mark all read"
          no-caps
          :disable="unreadCount === 0 || markingAll"
          :loading="markingAll"
          @click="markAllRead"
        />
      </div>

      <q-banner v-if="errorMessage" class="error-banner" rounded role="alert">
        {{ errorMessage }}
        <template #action>
          <q-btn flat label="Retry" no-caps @click="loadNotifications" />
        </template>
      </q-banner>

      <div v-if="loading" class="page-state">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading notifications...</p>
      </div>
      <div v-else-if="notifications.length === 0" class="empty-state">
        <div class="empty-icon"><q-icon name="notifications_none" /></div>
        <h2>You are all caught up</h2>
        <p>New order and message updates will appear here.</p>
      </div>
      <div v-else class="notification-list">
        <article
          v-for="notification in notifications"
          :key="notification.id"
          class="notification-card"
          :class="{ unread: notification.read_at === null }"
        >
          <div class="notification-icon" :class="iconClass(notification.notification_type)">
            <q-icon :name="iconName(notification.notification_type)" />
          </div>
          <div class="notification-copy">
            <div class="notification-head">
              <h2>{{ notification.title }}</h2>
              <small>{{ formatDate(notification.created_at) }}</small>
            </div>
            <p>{{ notification.body }}</p>
            <div class="notification-actions">
              <q-btn
                v-if="notification.link"
                flat
                dense
                color="primary"
                label="View update"
                no-caps
                @click="openNotification(notification)"
              />
              <q-btn
                v-if="notification.read_at === null"
                flat
                dense
                color="grey-7"
                label="Mark read"
                no-caps
                :loading="busyNotificationId === notification.id"
                :disable="busyNotificationId !== null"
                @click="markRead(notification)"
              />
            </div>
          </div>
          <span v-if="notification.read_at === null" class="unread-dot" aria-label="Unread" />
        </article>
      </div>
    </div>
  </q-page>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useQuasar } from 'quasar';
import { useRouter } from 'vue-router';

import {
  clearSession,
  SessionExpiredError,
  type CurrentAccount,
} from '@/services/auth';
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type AppNotification,
} from '@/services/notifications';

defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const notifications = ref<AppNotification[]>([]);
const loading = ref(true);
const markingAll = ref(false);
const busyNotificationId = ref<number | null>(null);
const errorMessage = ref('');

const unreadCount = computed(
  () => notifications.value.filter((item) => item.read_at === null).length,
);

function formatDate(value: string) {
  return new Intl.DateTimeFormat('en-GH', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function iconName(type: string) {
  if (type.startsWith('order_')) return 'receipt_long';
  if (type === 'message_new') return 'chat_bubble_outline';
  return 'notifications';
}

function iconClass(type: string) {
  if (type === 'order_completed' || type === 'order_ready') return 'positive';
  if (type === 'order_rejected' || type === 'order_cancelled') return 'negative';
  if (type === 'order_new') return 'new';
  return '';
}

async function handleFailure(reason: unknown) {
  if (reason instanceof SessionExpiredError) {
    clearSession();
    await router.replace({ name: 'login' });
    return;
  }
  errorMessage.value =
    reason instanceof Error
      ? reason.message
      : 'Notifications could not be loaded.';
}

async function loadNotifications() {
  loading.value = true;
  errorMessage.value = '';
  try {
    notifications.value = await fetchNotifications();
  } catch (reason) {
    await handleFailure(reason);
  } finally {
    loading.value = false;
  }
}

async function markRead(notification: AppNotification) {
  busyNotificationId.value = notification.id;
  try {
    await markNotificationRead(notification.id);
    notification.read_at = new Date().toISOString();
  } catch (reason) {
    await handleFailure(reason);
  } finally {
    busyNotificationId.value = null;
  }
}

async function markAllRead() {
  markingAll.value = true;
  try {
    await markAllNotificationsRead();
    const now = new Date().toISOString();
    notifications.value.forEach((notification) => {
      if (notification.read_at === null) notification.read_at = now;
    });
    $q.notify({
      type: 'positive',
      message: 'All notifications marked as read.',
      position: 'top',
    });
  } catch (reason) {
    await handleFailure(reason);
  } finally {
    markingAll.value = false;
  }
}

async function openNotification(notification: AppNotification) {
  if (notification.read_at === null) {
    await markNotificationRead(notification.id);
    notification.read_at = new Date().toISOString();
  }
  if (notification.link.startsWith('/#/')) {
    window.location.hash = notification.link.slice(3);
  } else {
    await router.push(notification.link);
  }
}

onMounted(loadNotifications);
</script>

<style scoped>
.notifications-page { min-height: calc(100vh - 68px); background: #f5f6f2; }
.notifications-content { width: min(100%, 920px); margin: 0 auto; padding: 34px 34px 50px; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-bottom: 24px; }
.eyebrow { margin: 0 0 7px; color: #7d8b81; font-size: 10px; font-weight: 750; letter-spacing: 1.5px; }
h1 { margin: 0; color: #24372d; font-size: clamp(26px, 4vw, 34px); }
.page-subtitle { margin: 7px 0 0; color: #78847c; font-size: 13px; }
.error-banner { margin-bottom: 16px; background: #fff0ed; color: #9c3024; }
.page-state, .empty-state { display: flex; min-height: 280px; flex-direction: column; align-items: center; justify-content: center; border: 1px solid #e7ebe5; border-radius: 17px; background: #fff; color: #7b8980; }
.empty-icon { display: grid; width: 54px; height: 54px; place-items: center; border-radius: 17px; background: #eaf1eb; color: #286347; font-size: 27px; }
.empty-state h2 { margin: 15px 0 7px; color: #304238; }
.empty-state p { margin: 0; }
.notification-list { display: flex; flex-direction: column; gap: 10px; }
.notification-card { display: flex; position: relative; align-items: flex-start; gap: 13px; padding: 15px 34px 15px 15px; border: 1px solid #e7ebe5; border-radius: 15px; background: #fff; }
.notification-card.unread { border-color: #cfe1d2; background: #eaf4ec; }
.notification-icon { display: grid; width: 42px; height: 42px; flex: 0 0 auto; place-items: center; border-radius: 13px; background: #edf1eb; color: #63766b; }
.notification-icon.new { background: #fff1e9; color: #c46b45; }
.notification-icon.positive { background: #e7f1e9; color: #286347; }
.notification-icon.negative { background: #ffebe6; color: #a94737; }
.notification-copy { min-width: 0; flex: 1; }
.notification-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.notification-head h2 { margin: 0; color: #304238; font-size: 14px; }
.notification-head small { flex: 0 0 auto; color: #98a198; font-size: 9px; }
.notification-copy p { margin: 6px 0 7px; color: #6f7d74; font-size: 12px; line-height: 1.5; }
.notification-actions { display: flex; gap: 4px; }
.unread-dot { position: absolute; top: 18px; right: 15px; width: 8px; height: 8px; border-radius: 50%; background: #d7694d; }
@media (max-width: 700px) { .notifications-content { padding: 25px 17px 35px; } .page-heading { align-items: flex-start; flex-direction: column; } .notification-head { align-items: flex-start; flex-direction: column; } }
</style>
