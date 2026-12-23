<template>
  <q-page class="dashboard-page q-pa-lg">
    <div class="page-heading">
      <div>
        <p class="eyebrow">VENDOR WORKSPACE</p>
        <h1>Welcome, {{ firstName }}</h1>
        <p class="page-subtitle">Your eatery overview and next steps.</p>
      </div>
      <q-chip color="white" text-color="primary" icon="storefront">
        Vendor account
      </q-chip>
    </div>

    <div class="summary-grid">
      <article v-for="summary in summaries" :key="summary.label" class="summary-card">
        <div class="summary-top">
          <span>{{ summary.label }}</span>
          <div class="summary-icon" :class="summary.color">
            <q-icon :name="summary.icon" />
          </div>
        </div>
        <strong class="summary-value">{{ summary.value }}</strong>
        <span class="summary-phase">{{ summary.phase }}</span>
      </article>
    </div>

    <section class="setup-panel">
      <div class="setup-illustration" aria-hidden="true">
        <q-icon name="storefront" />
      </div>
      <div class="setup-copy">
        <p class="eyebrow">GET YOUR EATERY READY</p>
        <h2>Your vendor workspace is ready</h2>
        <p>
          Keep your categories, food descriptions, prices, and availability up
          to date. Available food is visible to buyers as soon as it is saved.
        </p>
        <q-btn
          color="primary"
          icon="restaurant_menu"
          label="Manage menu"
          no-caps
          :to="{ name: 'vendor-menu' }"
        />
      </div>
    </section>

    <q-banner v-if="summaryError" class="summary-error" rounded role="alert">
      {{ summaryError }}
      <template #action>
        <q-btn flat label="Retry" no-caps @click="loadMenuSummary" />
      </template>
    </q-banner>

    <div class="section-heading">
      <div>
        <p class="eyebrow">ORDER ACTIVITY</p>
        <h2>Recent orders</h2>
      </div>
      <q-btn
        flat
        dense
        color="primary"
        label="Manage orders"
        :to="{ name: 'vendor-orders' }"
        no-caps
      />
    </div>

    <section v-if="orderSummaryLoading" class="empty-orders">
      <q-spinner-dots size="34px" color="primary" />
      <p>Loading order activity...</p>
    </section>
    <section v-else-if="orderSummaryError" class="empty-orders">
      <q-icon name="cloud_off" size="28px" />
      <p>{{ orderSummaryError }}</p>
    </section>
    <section v-else class="empty-orders">
      <div class="empty-icon"><q-icon name="receipt_long" /></div>
      <h3>{{ orderSummary.new_orders }} new {{ orderSummary.new_orders === 1 ? 'order' : 'orders' }}</h3>
      <p>
        {{ orderSummary.pending_orders }} pending ·
        {{ orderSummary.completed_orders }} completed ·
        GHS {{ Number(orderSummary.total_sales).toFixed(2) }} in completed sales
      </p>
    </section>
  </q-page>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

import {
  clearSession,
  SessionExpiredError,
  type CurrentAccount,
} from '@/services/auth';
import {
  fetchFoodItems,
  fetchVendorOrderSummary,
  type FoodItem,
  type VendorOrderSummary,
} from '@/services/menu';

const props = defineProps<{ account: CurrentAccount }>();
const router = useRouter();
const foodItems = ref<FoodItem[]>([]);
const summaryLoading = ref(true);
const summaryError = ref('');
const orderSummaryLoading = ref(true);
const orderSummaryError = ref('');
const orderSummary = ref<VendorOrderSummary>({
  new_orders: 0,
  pending_orders: 0,
  completed_orders: 0,
  total_sales: '0.00',
});
const firstName = computed(() => {
  const name = props.account.display_name.trim();
  return /^[+0-9]/.test(name) ? 'there' : name.split(/\s+/)[0] || 'there';
});

const availableCount = computed(
  () => foodItems.value.filter((item) => item.is_available).length,
);
const summaries = computed(() => [
  {
    label: 'Food items',
    value: summaryLoading.value
      ? 'Loading...'
      : summaryError.value
        ? 'Unavailable'
        : String(foodItems.value.length),
    icon: 'restaurant_menu',
    color: 'icon-menu',
    phase: 'Menu inventory',
  },
  {
    label: 'Available items',
    value: summaryLoading.value
      ? 'Loading...'
      : summaryError.value
        ? 'Unavailable'
        : String(availableCount.value),
    icon: 'check_circle',
    color: 'icon-completed',
    phase: 'Visible to buyers',
  },
  {
    label: 'Unavailable items',
    value: summaryLoading.value
      ? 'Loading...'
      : summaryError.value
        ? 'Unavailable'
        : String(foodItems.value.length - availableCount.value),
    icon: 'visibility_off',
    color: 'icon-orders',
    phase: 'Hidden from buyers',
  },
  {
    label: 'New orders',
    value: orderSummaryLoading.value
      ? 'Loading...'
      : String(orderSummary.value.new_orders),
    icon: 'shopping_bag',
    color: 'icon-orders',
    phase: 'Awaiting vendor action',
  },
  {
    label: 'Completed orders',
    value: orderSummaryLoading.value
      ? 'Loading...'
      : String(orderSummary.value.completed_orders),
    icon: 'task_alt',
    color: 'icon-completed',
    phase: 'Collected orders',
  },
  {
    label: 'Total sales',
    value: 'Not available yet',
    icon: 'payments',
    color: 'icon-sales',
    phase: 'Sales reporting - Later',
  },
]);

async function loadMenuSummary() {
  summaryLoading.value = true;
  summaryError.value = '';
  try {
    const [items, orders] = await Promise.all([
      fetchFoodItems(),
      fetchVendorOrderSummary(),
    ]);
    foodItems.value = items;
    orderSummary.value = orders;
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    orderSummaryError.value =
      reason instanceof Error ? reason.message : 'Order totals could not be loaded.';
    summaryError.value =
      reason instanceof Error ? reason.message : 'Menu totals could not be loaded.';
  } finally {
    summaryLoading.value = false;
    orderSummaryLoading.value = false;
  }
}

onMounted(loadMenuSummary);
</script>

<style scoped>
.dashboard-page {
  width: min(100%, 1160px);
  margin: 0 auto;
  padding: 36px 36px 50px;
}

.page-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 25px;
}

.eyebrow {
  margin: 0 0 8px;
  color: #7d8b81;
  font-size: 10px;
  font-weight: 750;
  letter-spacing: 1.5px;
}

h1 {
  margin: 0;
  color: #24372d;
  font-size: clamp(26px, 4vw, 34px);
  font-weight: 700;
  letter-spacing: -1px;
}

.page-subtitle {
  margin: 8px 0 0;
  color: #78847c;
  font-size: 14px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.summary-card {
  min-height: 143px;
  padding: 17px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.summary-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: #78847c;
  font-size: 12px;
}

.summary-icon {
  display: grid;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 10px;
  font-size: 17px;
}

.icon-menu {
  background: #eaf2eb;
  color: #327353;
}

.icon-orders {
  background: #fff1dd;
  color: #a77639;
}

.icon-completed {
  background: #e9f4ed;
  color: #438360;
}

.icon-sales {
  background: #e8f1e9;
  color: #286347;
}

.summary-value {
  display: block;
  margin-top: 14px;
  color: #34443b;
  font-size: 15px;
  font-weight: 650;
}

.summary-phase {
  display: block;
  margin-top: 5px;
  color: #929b95;
  font-size: 10px;
}

.setup-panel {
  display: flex;
  align-items: center;
  gap: 28px;
  margin-top: 22px;
  padding: 28px;
  border: 1px solid #e7ebe5;
  border-radius: 18px;
  background: #fff;
}

.setup-illustration {
  display: grid;
  width: 126px;
  height: 126px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 18px;
  background: linear-gradient(145deg, #eaf2eb, #f8f2e7);
  color: #316a4f;
}

.setup-illustration .q-icon {
  font-size: 58px;
}

.setup-copy {
  flex: 1;
}

.setup-copy .eyebrow {
  margin-bottom: 6px;
}

.setup-copy h2 {
  margin: 0;
  color: #2d4035;
  font-size: 20px;
  font-weight: 680;
}

.setup-copy p:not(.eyebrow) {
  max-width: 610px;
  margin: 9px 0 12px;
  color: #77837b;
  font-size: 13px;
  line-height: 1.6;
}

.section-heading {
  display: flex;
  align-items: end;
  justify-content: space-between;
  margin: 31px 0 14px;
}

.section-heading .eyebrow {
  margin-bottom: 4px;
}

.section-heading h2 {
  margin: 0;
  color: #2a3a31;
  font-size: 20px;
  font-weight: 650;
}

.summary-error {
  margin-bottom: 16px;
  background: #fff0ed;
  color: #9c3024;
}

.empty-orders {
  display: flex;
  min-height: 190px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 26px;
  border: 1px dashed #dce2da;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.68);
  text-align: center;
}

.empty-icon {
  display: grid;
  width: 45px;
  height: 45px;
  place-items: center;
  border-radius: 14px;
  background: #edf2ed;
  color: #527a61;
  font-size: 22px;
}

.empty-orders h3 {
  margin: 13px 0 5px;
  color: #35473c;
  font-size: 15px;
  font-weight: 650;
}

.empty-orders p {
  max-width: 460px;
  margin: 0;
  color: #849087;
  font-size: 12px;
  line-height: 1.6;
}

@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .dashboard-page {
    padding: 25px 17px 30px;
  }

  .page-heading {
    align-items: start;
  }

  .setup-panel {
    gap: 17px;
    padding: 20px;
  }

  .setup-illustration {
    width: 86px;
    height: 86px;
  }

  .setup-illustration .q-icon {
    font-size: 42px;
  }
}

@media (max-width: 480px) {
  .page-heading {
    display: block;
  }

  .page-heading :deep(.q-chip) {
    margin: 12px 0 0;
  }

  .summary-grid {
    grid-template-columns: 1fr;
  }

  .summary-card {
    min-height: 112px;
  }

  .setup-panel {
    align-items: start;
    flex-direction: column;
  }

  .setup-illustration {
    width: 62px;
    height: 62px;
    border-radius: 15px;
  }

  .setup-illustration .q-icon {
    font-size: 32px;
  }
}
</style>
