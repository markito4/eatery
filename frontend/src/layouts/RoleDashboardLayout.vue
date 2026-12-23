<template>
  <q-layout view="hHh Lpr lFf" class="dashboard-layout">
    <q-drawer
      v-model="drawerOpen"
      show-if-above
      :breakpoint="960"
      :width="248"
      bordered
      class="dashboard-drawer"
    >
      <div class="sidebar-content">
        <div class="sidebar-brand" aria-label="GridEats">
          <img :src="siteLogo" alt="GridEats" />
        </div>
        <q-list class="navigation-list" aria-label="Main navigation">
          <q-item-label header class="navigation-heading">DASHBOARD</q-item-label>
          <q-item
            v-for="item in navigation"
            :key="item.label"
            :to="item.available && item.routeName ? { name: item.routeName } : undefined"
            :clickable="item.available"
            :disable="!item.available"
            :active="route.name === item.routeName"
            active-class="navigation-active"
            class="navigation-item"
            :aria-label="item.available ? item.label : `${item.label}, available in ${item.phase}`"
          >
            <q-item-section avatar>
              <q-icon :name="item.icon" />
            </q-item-section>
            <q-item-section>{{ item.label }}</q-item-section>
            <q-item-section v-if="item.count" side>
              <q-badge color="primary" text-color="white">
                {{ item.count > 99 ? '99+' : item.count }}
              </q-badge>
            </q-item-section>
            <q-item-section v-if="!item.available" side>
              <span class="navigation-phase">{{ item.phase }}</span>
            </q-item-section>
          </q-item>
        </q-list>
        <q-item v-if="account" class="sidebar-profile">
          <q-item-section avatar>
            <q-avatar color="secondary" text-color="primary" size="38px">
              {{ initials }}
            </q-avatar>
          </q-item-section>
          <q-item-section>
            <span class="sidebar-profile-phone">{{ account.phone_number }}</span>
            <span class="sidebar-profile-role">{{ roleLabel }}</span>
          </q-item-section>
        </q-item>
      </div>
    </q-drawer>

    <q-page-container>
      <div class="dashboard-toolbar">
        <q-btn
          v-if="$q.screen.lt.md"
          flat
          round
          dense
          icon="menu"
          aria-label="Open navigation"
          @click="drawerOpen = !drawerOpen"
        />
        <q-space />
        <q-btn flat round icon="logout" aria-label="Sign out" @click="signOut" />
      </div>

      <div v-if="loading" class="page-state">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading your dashboard...</p>
      </div>
      <div v-else-if="loadError" class="page-state">
        <q-banner class="load-error" rounded role="alert">
          {{ loadError }}
        </q-banner>
        <q-btn color="primary" label="Try again" no-caps @click="loadAccount" />
      </div>
      <router-view v-else-if="account" #default="{ Component }">
        <component :is="Component" :account="account" />
      </router-view>
    </q-page-container>

    <q-footer v-if="$q.screen.lt.md" class="mobile-footer">
      <q-tabs dense no-caps align="justify" class="mobile-tabs">
        <q-route-tab exact :to="{ name: homeName }" icon="dashboard" label="Home" />
        <q-route-tab
          v-if="role === 'vendor'"
          :to="{ name: 'vendor-menu' }"
          icon="restaurant_menu"
          label="Menu"
          exact
        />
        <q-route-tab
          v-if="role === 'buyer'"
          :to="{ name: 'buyer-menu' }"
          icon="restaurant_menu"
          label="Menu"
          exact
        />
        <q-route-tab
          v-if="role === 'buyer'"
          :to="{ name: 'buyer-cart' }"
          icon="shopping_bag"
          label="Cart"
          exact
        />
        <q-route-tab
          v-if="role === 'vendor'"
          :to="{ name: 'vendor-orders' }"
          icon="receipt_long"
          label="Orders"
          exact
        />
        <q-route-tab
          v-if="role === 'buyer'"
          :to="{ name: 'buyer-orders' }"
          icon="receipt_long"
          label="Orders"
          exact
        />
        <q-route-tab
          :to="{ name: role === 'vendor' ? 'vendor-messages' : 'buyer-messages' }"
          icon="chat_bubble_outline"
          label="Messages"
          exact
        />
        <q-route-tab
          :to="{ name: role === 'vendor' ? 'vendor-notifications' : 'buyer-notifications' }"
          icon="notifications_none"
          label="Notifications"
          exact
        />
      </q-tabs>
    </q-footer>
  </q-layout>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import {
  clearSession,
  fetchCurrentAccount,
  SessionExpiredError,
  type CurrentAccount,
} from '@/services/auth';
import siteLogo from '@/assets/logo.png';
import { fetchConversations } from '@/services/messaging';
import { fetchMyOrders, fetchVendorOrderSummary } from '@/services/menu';
import { fetchUnreadNotificationCount } from '@/services/notifications';

interface NavigationItem {
  label: string;
  icon: string;
  phase: string;
  available: boolean;
  routeName?: string;
  count?: number;
}

const route = useRoute();
const router = useRouter();
const account = ref<CurrentAccount | null>(null);
const loading = ref(true);
const loadError = ref('');
const drawerOpen = ref(false);
const unreadMessages = ref(0);
const activityOrderCount = ref(0);
const unreadNotifications = ref(0);
let activityCountTimer: number | null = null;
let activityCountRefreshPending = false;

const role = computed(() =>
  route.path === '/vendor' || route.path.startsWith('/vendor/') ? 'vendor' : 'buyer',
);
const roleLabel = computed(() => (role.value === 'vendor' ? 'Vendor' : 'Buyer'));
const homeName = computed(() => role.value);
const initials = computed(() => {
  const name = account.value?.display_name.trim() ?? '';
  if (!name || /^[+0-9]/.test(name)) {
    return role.value === 'vendor' ? 'V' : 'B';
  }
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
});

const navigation = computed<NavigationItem[]>(() =>
  role.value === 'vendor'
    ? [
        {
          label: 'Dashboard',
          icon: 'space_dashboard',
          phase: '',
          available: true,
          routeName: 'vendor',
        },
        {
          label: 'Manage Menu',
          icon: 'restaurant_menu',
          phase: '',
          available: true,
          routeName: 'vendor-menu',
        },
        {
          label: 'Orders',
          icon: 'receipt_long',
          phase: '',
          available: true,
          routeName: 'vendor-orders',
          count: activityOrderCount.value,
        },
        {
          label: 'Messages',
          icon: 'chat_bubble_outline',
          phase: '',
          available: true,
          routeName: 'vendor-messages',
          count: unreadMessages.value,
        },
        {
          label: 'Notifications',
          icon: 'notifications_none',
          phase: '',
          available: true,
          routeName: 'vendor-notifications',
          count: unreadNotifications.value,
        },
        { label: 'Settings', icon: 'settings', phase: 'Later', available: false },
      ]
    : [
        { label: 'Home', icon: 'home', phase: '', available: true, routeName: 'buyer' },
        {
          label: 'Menu',
          icon: 'restaurant_menu',
          phase: '',
          available: true,
          routeName: 'buyer-menu',
        },
        {
          label: 'Cart',
          icon: 'shopping_bag',
          phase: '',
          available: true,
          routeName: 'buyer-cart',
        },
        {
          label: 'My Orders',
          icon: 'receipt_long',
          phase: '',
          available: true,
          routeName: 'buyer-orders',
          count: activityOrderCount.value,
        },
        {
          label: 'Messages',
          icon: 'chat_bubble_outline',
          phase: '',
          available: true,
          routeName: 'buyer-messages',
          count: unreadMessages.value,
        },
        {
          label: 'Notifications',
          icon: 'notifications_none',
          phase: '',
          available: true,
          routeName: 'buyer-notifications',
          count: unreadNotifications.value,
        },
        { label: 'Profile', icon: 'person_outline', phase: 'Later', available: false },
      ],
);

async function loadAccount() {
  loading.value = true;
  loadError.value = '';
  try {
    const currentAccount = await fetchCurrentAccount();
    if (currentAccount.role !== role.value) {
      await router.replace({ name: currentAccount.role });
      return;
    }
    account.value = currentAccount;
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    loadError.value =
      reason instanceof Error ? reason.message : 'Your dashboard could not be loaded.';
  } finally {
    loading.value = false;
  }
}

function signOut() {
  clearSession();
  if (activityCountTimer !== null) window.clearInterval(activityCountTimer);
  void router.replace({ name: 'login' });
}

async function fetchOrderActivityCount(activeRole: 'buyer' | 'vendor') {
  if (activeRole === 'vendor') {
    return (await fetchVendorOrderSummary()).new_orders;
  }
  const orders = await fetchMyOrders();
  return orders.filter((order) => order.status === 'accepted').length;
}

async function loadSidebarActivityCounts() {
  if (activityCountRefreshPending) return;
  activityCountRefreshPending = true;
  const activeRole = role.value;
  try {
    const results = await Promise.allSettled([
      fetchConversations().then((conversations) =>
        conversations.reduce((total, conversation) => total + conversation.unread_count, 0),
      ),
      fetchOrderActivityCount(activeRole),
      fetchUnreadNotificationCount(),
    ]);
    if (role.value !== activeRole) return;

    if (
      results.some(
        (result) => result.status === 'rejected' && result.reason instanceof SessionExpiredError,
      )
    ) {
      clearSession();
      if (activityCountTimer !== null) window.clearInterval(activityCountTimer);
      await router.replace({ name: 'login' });
      return;
    }

    const [messages, orders, notifications] = results;
    if (messages.status === 'fulfilled') {
      unreadMessages.value = messages.value;
    } else {
      console.error('The unread message count could not be refreshed.', messages.reason);
    }
    if (orders.status === 'fulfilled') {
      activityOrderCount.value = orders.value;
    } else {
      console.error('The order count could not be refreshed.', orders.reason);
    }
    if (notifications.status === 'fulfilled') {
      unreadNotifications.value = notifications.value;
    } else {
      console.error('The unread notification count could not be refreshed.', notifications.reason);
    }
  } finally {
    activityCountRefreshPending = false;
  }
}

onMounted(() => {
  void loadAccount();
  void loadSidebarActivityCounts();
  activityCountTimer = window.setInterval(() => {
    void loadSidebarActivityCounts();
  }, 2000);
});
onBeforeUnmount(() => {
  if (activityCountTimer !== null) window.clearInterval(activityCountTimer);
});
watch(role, () => {
  void loadAccount();
  void loadSidebarActivityCounts();
});
</script>

<style scoped>
.dashboard-layout {
  background: #f5f6f2;
  color: #23332b;
}

.dashboard-toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  min-height: 68px;
  padding: 0 25px;
  background: #fff;
  color: #21372d;
  border-bottom: 1px solid #e8ebe6;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 9px;
  padding: 18px 12px;
}

.sidebar-brand img {
  display: block;
  width: 100%;
  max-width: 185px;
  height: auto;
  object-fit: contain;
}

.sidebar-content {
  display: flex;
  min-height: 100%;
  flex-direction: column;
}

.navigation-list {
  flex: 1;
}

.dashboard-drawer {
  background: #fff;
  color: #334139;
}

.navigation-list {
  padding: 0 12px;
}

.navigation-heading {
  color: #98a19b;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.3px;
}

.navigation-item {
  min-height: 45px;
  margin: 3px 0;
  border-radius: 10px;
  color: #66736b;
  font-size: 13px;
}

.navigation-item :deep(.q-item__section--avatar) {
  min-width: 38px;
}

.sidebar-profile {
  min-height: 60px;
  margin: auto 12px 16px;
  padding-left: 16px;
  border-radius: 10px;
  border-top: 1px solid #e8ebe6;
}

.sidebar-profile :deep(.q-item__section--avatar) {
  min-width: 48px;
}

.sidebar-profile-phone {
  overflow: hidden;
  color: #334139;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-profile-role {
  margin-top: 3px;
  color: #78847c;
  font-size: 11px;
}

.navigation-active {
  background: #eaf2eb;
  color: #1c6248;
  font-weight: 650;
}

.navigation-phase {
  color: #a4aca6;
  font-size: 10px;
}

.page-state {
  display: flex;
  min-height: calc(100vh - 68px);
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 24px;
  text-align: center;
}

.page-state p {
  margin: 0;
  color: #69756e;
}

.load-error {
  max-width: 420px;
  margin-bottom: 8px;
  background: #fff0ed;
  color: #9c3024;
}

.mobile-footer {
  border-top: 1px solid #e7eae5;
  background: #fff;
}

.mobile-tabs {
  min-height: 62px;
  color: #79847d;
}

@media (max-width: 599px) {
  .dashboard-toolbar {
    min-height: 60px;
    padding: 0 12px;
  }
}
</style>
