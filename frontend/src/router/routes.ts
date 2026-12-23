import type { RouteRecordRaw } from 'vue-router';

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'login',
    component: () => import('@/pages/LoginPage.vue'),
  },
  {
    path: '/buyer',
    component: () => import('@/layouts/RoleDashboardLayout.vue'),
    children: [
      {
        path: '',
        name: 'buyer',
        component: () => import('@/pages/BuyerDashboardPage.vue'),
      },
      {
        path: 'menu',
        name: 'buyer-menu',
        component: () => import('@/pages/BuyerMenuPage.vue'),
      },
      {
        path: 'cart',
        name: 'buyer-cart',
        component: () => import('@/pages/BuyerCartPage.vue'),
      },
      {
        path: 'orders',
        name: 'buyer-orders',
        component: () => import('@/pages/BuyerOrdersPage.vue'),
      },
      {
        path: 'messages',
        name: 'buyer-messages',
        component: () => import('@/pages/MessagesPage.vue'),
      },
      {
        path: 'notifications',
        name: 'buyer-notifications',
        component: () => import('@/pages/NotificationsPage.vue'),
      },
    ],
  },
  {
    path: '/vendor',
    component: () => import('@/layouts/RoleDashboardLayout.vue'),
    children: [
      {
        path: '',
        name: 'vendor',
        component: () => import('@/pages/VendorDashboardPage.vue'),
      },
      {
        path: 'menu',
        name: 'vendor-menu',
        component: () => import('@/pages/VendorMenuPage.vue'),
      },
      {
        path: 'orders',
        name: 'vendor-orders',
        component: () => import('@/pages/VendorOrdersPage.vue'),
      },
      {
        path: 'messages',
        name: 'vendor-messages',
        component: () => import('@/pages/MessagesPage.vue'),
      },
      {
        path: 'notifications',
        name: 'vendor-notifications',
        component: () => import('@/pages/NotificationsPage.vue'),
      },
    ],
  },

  // Always leave this as last one,
  // but you can also remove it
  {
    path: '/:catchAll(.*)*',
    component: () => import('@/pages/ErrorNotFound.vue'),
  },
];

export default routes;
