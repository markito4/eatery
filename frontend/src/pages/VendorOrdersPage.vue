<template>
  <q-page class="vendor-orders-page">
    <div class="orders-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">ORDER MANAGEMENT</p>
          <h1>Customer orders</h1>
          <p class="page-subtitle">Accept, prepare, complete, or reject pickup orders.</p>
        </div>
        <q-btn
          flat
          color="primary"
          icon="refresh"
          label="Refresh"
          no-caps
          :loading="loading"
          @click="loadPage"
        />
      </div>

      <div class="summary-grid">
        <article class="summary-card">
          <div class="summary-icon"><q-icon name="notifications_active" /></div>
          <div><span>New orders</span><strong>{{ summary?.new_orders ?? '—' }}</strong></div>
        </article>
        <article class="summary-card">
          <div class="summary-icon preparing"><q-icon name="soup_kitchen" /></div>
          <div><span>Pending orders</span><strong>{{ summary?.pending_orders ?? '—' }}</strong></div>
        </article>
        <article class="summary-card">
          <div class="summary-icon completed"><q-icon name="task_alt" /></div>
          <div><span>Completed</span><strong>{{ summary?.completed_orders ?? '—' }}</strong></div>
        </article>
        <article class="summary-card">
          <div class="summary-icon sales"><q-icon name="payments" /></div>
          <div><span>Total sales</span><strong>GHS {{ Number(summary?.total_sales ?? 0).toFixed(2) }}</strong></div>
        </article>
      </div>

      <q-banner v-if="errorMessage" class="error-banner" rounded role="alert">
        {{ errorMessage }}
        <template #action>
          <q-btn flat label="Retry" no-caps @click="loadPage" />
        </template>
      </q-banner>

      <div class="filter-row">
        <q-tabs v-model="statusFilter" no-caps dense align="left" class="status-tabs">
          <q-tab name="" label="All" />
          <q-tab name="pending" label="New" />
          <q-tab name="accepted" label="Accepted" />
          <q-tab name="preparing" label="Preparing" />
          <q-tab name="ready" label="Ready" />
          <q-tab name="completed" label="Completed" />
        </q-tabs>
      </div>

      <div v-if="loading" class="page-state">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading customer orders...</p>
      </div>
      <div v-else-if="orders.length === 0" class="empty-state">
        <div class="empty-icon"><q-icon name="receipt_long" /></div>
        <h2>No orders in this view</h2>
        <p>New customer pickup orders will appear here.</p>
      </div>
      <div v-else class="order-list">
        <article v-for="order in orders" :key="order.id" class="order-card">
          <div class="order-head">
            <div>
              <p class="eyebrow">ORDER #{{ order.id }}</p>
              <h2>{{ order.buyer_name }}</h2>
              <span>{{ order.buyer_phone }}</span>
            </div>
            <div class="order-head-end">
              <q-badge :color="statusColor(order.status)" :text-color="statusTextColor(order.status)">
                {{ statusLabel(order.status) }}
              </q-badge>
              <small>{{ formatDate(order.created_at) }}</small>
            </div>
          </div>
          <div class="order-body">
            <div class="order-items">
              <div v-for="item in order.items" :key="item.id" class="order-line">
                <span>{{ item.quantity }} x {{ item.name }}</span>
                <strong>GHS {{ Number(item.line_total).toFixed(2) }}</strong>
              </div>
            </div>
            <div class="order-actions">
              <div class="order-total">
                <span>Total</span>
                <strong>GHS {{ Number(order.total).toFixed(2) }}</strong>
              </div>
              <div v-if="availableActions(order.status).length" class="action-buttons">
                <q-btn
                  v-for="action in availableActions(order.status)"
                  :key="action.status"
                  :outline="action.status === 'rejected' || action.status === 'cancelled'"
                  :color="action.status === 'rejected' || action.status === 'cancelled' ? 'negative' : 'primary'"
                  :label="action.label"
                  no-caps
                  :loading="busyOrderId === order.id"
                  :disable="busyOrderId !== null"
                  @click="changeStatus(order, action.status)"
                />
              </div>
              <span v-else class="terminal-label">No further actions</span>
            </div>
          </div>
        </article>
      </div>
    </div>
  </q-page>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import { useQuasar } from 'quasar';
import { useRouter } from 'vue-router';

import {
  clearSession,
  SessionExpiredError,
  type CurrentAccount,
} from '@/services/auth';
import {
  fetchVendorOrders,
  fetchVendorOrderSummary,
  setVendorOrderStatus,
  type BuyerOrder,
  type VendorOrderSummary,
} from '@/services/menu';

defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const orders = ref<BuyerOrder[]>([]);
const summary = ref<VendorOrderSummary | null>(null);
const statusFilter = ref('');
const loading = ref(true);
const errorMessage = ref('');
const busyOrderId = ref<number | null>(null);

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

function availableActions(status: string) {
  if (status === 'pending') {
    return [
      { status: 'accepted', label: 'Accept' },
      { status: 'rejected', label: 'Reject' },
    ];
  }
  if (status === 'accepted') {
    return [
      { status: 'preparing', label: 'Start preparing' },
      { status: 'rejected', label: 'Reject' },
    ];
  }
  if (status === 'preparing') {
    return [{ status: 'ready', label: 'Mark ready' }];
  }
  if (status === 'ready') {
    return [{ status: 'completed', label: 'Mark completed' }];
  }
  return [];
}

async function handleFailure(reason: unknown) {
  if (reason instanceof SessionExpiredError) {
    clearSession();
    await router.replace({ name: 'login' });
    return;
  }
  errorMessage.value =
    reason instanceof Error ? reason.message : 'Orders could not be loaded.';
}

async function loadPage() {
  loading.value = true;
  errorMessage.value = '';
  try {
    const [orderList, orderSummary] = await Promise.all([
      fetchVendorOrders(statusFilter.value || undefined),
      fetchVendorOrderSummary(),
    ]);
    orders.value = orderList;
    summary.value = orderSummary;
  } catch (reason) {
    await handleFailure(reason);
  } finally {
    loading.value = false;
  }
}

async function changeStatus(order: BuyerOrder, status: string) {
  busyOrderId.value = order.id;
  errorMessage.value = '';
  try {
    await setVendorOrderStatus(order.id, status);
    await loadPage();
    $q.notify({
      type: 'positive',
      message: `Order #${order.id} updated to ${statusLabel(status).toLowerCase()}.`,
      position: 'top',
    });
  } catch (reason) {
    await handleFailure(reason);
  } finally {
    busyOrderId.value = null;
  }
}

watch(statusFilter, () => void loadPage());
onMounted(loadPage);
</script>

<style scoped>
.vendor-orders-page { min-height: calc(100vh - 68px); background: #f5f6f2; }
.orders-content { width: min(100%, 1160px); margin: 0 auto; padding: 34px 34px 50px; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-bottom: 22px; }
.eyebrow { margin: 0 0 7px; color: #7d8b81; font-size: 10px; font-weight: 750; letter-spacing: 1.5px; }
h1 { margin: 0; color: #24372d; font-size: clamp(26px, 4vw, 34px); }
.page-subtitle { margin: 7px 0 0; color: #78847c; font-size: 13px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
.summary-card { display: flex; align-items: center; gap: 11px; min-height: 88px; padding: 14px; border: 1px solid #e7ebe5; border-radius: 14px; background: #fff; }
.summary-card div:last-child { display: flex; flex-direction: column; gap: 4px; }
.summary-card span { color: #78847c; font-size: 11px; }
.summary-card strong { color: #304238; font-size: 15px; }
.summary-icon { display: grid; width: 38px; height: 38px; flex: 0 0 auto; place-items: center; border-radius: 12px; background: #fff1e9; color: #c46b45; }
.summary-icon.preparing { background: #e8f1e9; color: #286347; }
.summary-icon.completed { background: #e7f1e9; color: #286347; }
.summary-icon.sales { background: #edf0e5; color: #687b48; }
.error-banner { margin-bottom: 16px; background: #fff0ed; color: #9c3024; }
.filter-row { margin-bottom: 14px; border-bottom: 1px solid #e2e7df; }
.status-tabs { color: #758078; }
.page-state, .empty-state { display: flex; min-height: 260px; flex-direction: column; align-items: center; justify-content: center; border: 1px solid #e7ebe5; border-radius: 16px; background: #fff; color: #7b8980; }
.empty-icon { display: grid; width: 54px; height: 54px; place-items: center; border-radius: 17px; background: #eaf1eb; color: #286347; font-size: 27px; }
.empty-state h2 { margin: 15px 0 7px; color: #304238; }
.empty-state p { margin: 0; }
.order-list { display: flex; flex-direction: column; gap: 12px; }
.order-card { border: 1px solid #e7ebe5; border-radius: 15px; background: #fff; }
.order-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 15px; padding: 15px 17px 12px; border-bottom: 1px solid #edf0eb; }
.order-head h2 { margin: 0 0 3px; color: #304238; font-size: 16px; }
.order-head span, .order-head small { color: #7d8981; font-size: 11px; }
.order-head-end { display: flex; align-items: flex-end; flex-direction: column; gap: 7px; }
.order-body { display: grid; grid-template-columns: minmax(0, 1fr) 230px; gap: 18px; padding: 14px 17px 16px; }
.order-items { min-width: 0; }
.order-line { display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; color: #5d6962; font-size: 12px; }
.order-line strong { color: #35473c; white-space: nowrap; }
.order-actions { display: flex; align-items: flex-end; flex-direction: column; }
.order-total { display: flex; align-items: baseline; gap: 8px; margin-bottom: 12px; }
.order-total span { color: #7d8981; font-size: 11px; }
.order-total strong { color: #286347; font-size: 16px; }
.action-buttons { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 7px; }
.terminal-label { color: #9aa39d; font-size: 11px; }
@media (max-width: 850px) { .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 700px) { .orders-content { padding: 25px 17px 35px; } .page-heading { align-items: flex-start; flex-direction: column; } .order-body { grid-template-columns: 1fr; } .order-actions { align-items: stretch; } .action-buttons { justify-content: flex-start; } }
@media (max-width: 480px) { .summary-grid { grid-template-columns: 1fr 1fr; } .summary-card { min-height: 82px; } }
</style>
