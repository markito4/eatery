<template>
  <q-page class="orders-page">
    <div class="orders-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">ORDER HISTORY</p>
          <h1>My orders</h1>
          <p class="page-subtitle">Track your pickup orders and their latest status.</p>
        </div>
        <q-btn
          flat
          color="primary"
          icon="restaurant_menu"
          label="Browse menu"
          :to="{ name: 'buyer-menu' }"
          no-caps
        />
      </div>

      <q-banner v-if="errorMessage" class="error-banner" rounded role="alert">
        {{ errorMessage }}
        <template #action>
          <q-btn flat label="Retry" no-caps @click="loadOrders" />
        </template>
      </q-banner>

      <div v-if="loading" class="page-state">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading your orders...</p>
      </div>
      <div v-else-if="orders.length === 0" class="empty-state">
        <div class="empty-icon"><q-icon name="receipt_long" /></div>
        <h2>No orders yet</h2>
        <p>When you place a pickup order, it will appear here.</p>
        <q-btn
          color="primary"
          icon="restaurant_menu"
          label="Explore the menu"
          :to="{ name: 'buyer-menu' }"
          no-caps
        />
      </div>
      <div v-else class="orders-list">
        <article v-for="order in orders" :key="order.id" class="order-card">
          <div class="order-card-head">
            <div>
              <p class="eyebrow">ORDER #{{ order.id }}</p>
              <h2>{{ formatDate(order.created_at) }}</h2>
            </div>
            <q-badge :color="statusColor(order.status)" :text-color="statusTextColor(order.status)">
              {{ statusLabel(order.status) }}
            </q-badge>
          </div>
          <div class="status-track" aria-label="Order progress">
            <div
              v-for="step in trackingSteps"
              :key="step.status"
              class="status-step"
              :class="{ active: isStepActive(order.status, step.status) }"
            >
              <span class="status-dot"><q-icon :name="step.icon" /></span>
              <small>{{ step.label }}</small>
            </div>
          </div>
          <div class="order-items">
            <div v-for="item in order.items" :key="item.id" class="order-line">
              <span>{{ item.quantity }} x {{ item.name }}</span>
              <strong>GHS {{ Number(item.line_total).toFixed(2) }}</strong>
            </div>
          </div>
          <div class="order-card-foot">
            <div>
              <span>Order total</span>
              <strong>GHS {{ Number(order.total).toFixed(2) }}</strong>
            </div>
            <q-btn
              v-if="order.status === 'pending'"
              outline
              color="negative"
              label="Cancel order"
              no-caps
              :loading="busyOrderId === order.id"
              @click="cancelTarget = order"
            />
          </div>
        </article>
      </div>
    </div>

    <q-dialog v-model="cancelDialog" :persistent="busyOrderId !== null">
      <q-card class="confirm-card">
        <q-card-section>
          <h2>Cancel order #{{ cancelTarget?.id }}?</h2>
          <p>This action cannot be undone.</p>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn
            flat
            label="Keep order"
            no-caps
            :disable="busyOrderId !== null"
            @click="cancelDialog = false"
          />
          <q-btn
            color="negative"
            label="Cancel order"
            no-caps
            :loading="busyOrderId !== null"
            @click="cancelOrder"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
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
  cancelMyOrder,
  fetchMyOrders,
  type BuyerOrder,
} from '@/services/menu';

defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const orders = ref<BuyerOrder[]>([]);
const loading = ref(true);
const errorMessage = ref('');
const busyOrderId = ref<number | null>(null);
const cancelTarget = ref<BuyerOrder | null>(null);

const cancelDialog = computed({
  get: () => cancelTarget.value !== null,
  set: (open) => {
    if (!open) cancelTarget.value = null;
  },
});
const trackingSteps = [
  { status: 'pending', label: 'Placed', icon: 'receipt_long' },
  { status: 'accepted', label: 'Accepted', icon: 'check' },
  { status: 'preparing', label: 'Preparing', icon: 'soup_kitchen' },
  { status: 'ready', label: 'Ready', icon: 'takeout_dining' },
  { status: 'completed', label: 'Collected', icon: 'task_alt' },
];

function formatDate(value: string) {
  return new Intl.DateTimeFormat('en-GH', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));
}

function statusLabel(status: string) {
  return status.charAt(0).toUpperCase() + status.slice(1);
}

function statusColor(status: string) {
  if (status === 'completed') return 'positive';
  if (status === 'rejected' || status === 'cancelled') return 'negative';
  if (status === 'ready') return 'accent';
  return 'secondary';
}

function statusTextColor(status: string) {
  return status === 'pending' || status === 'ready' ? 'primary' : 'white';
}

function isStepActive(orderStatus: string, stepStatus: string) {
  if (['rejected', 'cancelled'].includes(orderStatus)) return false;
  const orderIndex = trackingSteps.findIndex((step) => step.status === orderStatus);
  const stepIndex = trackingSteps.findIndex((step) => step.status === stepStatus);
  return orderIndex >= 0 && stepIndex <= orderIndex;
}

async function loadOrders() {
  loading.value = true;
  errorMessage.value = '';
  try {
    orders.value = await fetchMyOrders();
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    errorMessage.value =
      reason instanceof Error ? reason.message : 'Your orders could not be loaded.';
  } finally {
    loading.value = false;
  }
}

async function cancelOrder() {
  if (!cancelTarget.value) return;
  busyOrderId.value = cancelTarget.value.id;
  try {
    const updated = await cancelMyOrder(cancelTarget.value.id);
    orders.value = orders.value.map((order) =>
      order.id === updated.id ? updated : order,
    );
    cancelTarget.value = null;
    $q.notify({ type: 'positive', message: 'Order cancelled.', position: 'top' });
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    $q.notify({
      type: 'negative',
      message: reason instanceof Error ? reason.message : 'The order could not be cancelled.',
      position: 'top',
    });
  } finally {
    busyOrderId.value = null;
  }
}

onMounted(loadOrders);
</script>

<style scoped>
.orders-page { min-height: calc(100vh - 68px); background: #f5f6f2; }
.orders-content { width: min(100%, 1160px); margin: 0 auto; padding: 34px 34px 50px; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-bottom: 24px; }
.eyebrow { margin: 0 0 7px; color: #7d8b81; font-size: 10px; font-weight: 750; letter-spacing: 1.5px; }
h1 { margin: 0; color: #24372d; font-size: clamp(26px, 4vw, 34px); }
.page-subtitle { margin: 7px 0 0; color: #78847c; font-size: 13px; }
.error-banner { margin-bottom: 16px; background: #fff0ed; color: #9c3024; }
.page-state, .empty-state { display: flex; min-height: 280px; flex-direction: column; align-items: center; justify-content: center; border: 1px solid #e7ebe5; border-radius: 17px; background: #fff; color: #7b8980; }
.empty-icon { display: grid; width: 54px; height: 54px; place-items: center; border-radius: 17px; background: #eaf1eb; color: #286347; font-size: 27px; }
.empty-state h2 { margin: 15px 0 7px; color: #304238; }
.empty-state p { margin: 0 0 17px; }
.orders-list { display: flex; flex-direction: column; gap: 14px; }
.order-card { padding: 18px; border: 1px solid #e7ebe5; border-radius: 16px; background: #fff; }
.order-card-head, .order-card-foot { display: flex; align-items: center; justify-content: space-between; gap: 15px; }
.order-card-head h2 { margin: 0; color: #304238; font-size: 16px; }
.status-track { display: grid; grid-template-columns: repeat(5, 1fr); margin: 20px 0; }
.status-step { display: flex; align-items: center; flex-direction: column; color: #a1aaa4; }
.status-dot { display: grid; width: 34px; height: 34px; place-items: center; border: 1px solid #dde3dc; border-radius: 50%; background: #f6f7f4; }
.status-step.active { color: #286347; }
.status-step.active .status-dot { border-color: #286347; background: #e8f1ea; }
.status-step small { margin-top: 6px; font-size: 10px; }
.order-items { border-top: 1px solid #edf0eb; border-bottom: 1px solid #edf0eb; }
.order-line { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0; color: #5d6962; font-size: 12px; }
.order-card-foot { padding-top: 14px; }
.order-card-foot div { display: flex; align-items: baseline; gap: 10px; }
.order-card-foot span { color: #7d8981; font-size: 12px; }
.order-card-foot strong { color: #286347; font-size: 17px; }
.confirm-card { width: min(100%, 400px); border-radius: 16px; }
.confirm-card h2 { margin: 0 0 7px; color: #304238; }
.confirm-card p { margin: 0; color: #78847c; }
@media (max-width: 700px) { .orders-content { padding: 25px 17px 35px; } .page-heading { align-items: flex-start; flex-direction: column; } .status-step small { text-align: center; } }
</style>
