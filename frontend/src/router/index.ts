import { defineRouter } from '#q-app';
import {
  createMemoryHistory,
  createRouter,
  createWebHashHistory,
  createWebHistory,
} from 'vue-router';

import routes from './routes';

/*
 * If not building with SSR mode, you can
 * directly export the Router instantiation;
 *
 * The function below can be async too; either use
 * async/await or return a Promise which resolves
 * with the Router instance.
 */

export default defineRouter((/* { store, ssrContext } */) => {
  const createHistory = import.meta.env.QUASAR_SERVER
    ? createMemoryHistory
    : (import.meta.env.QUASAR_VUE_ROUTER_MODE === 'history' ? createWebHistory : createWebHashHistory);

  const Router = createRouter({
    scrollBehavior: () => ({ left: 0, top: 0 }),
    routes,

    // Leave this as is and make changes in quasar.conf.js instead!
    // quasar.conf.js -> build -> vueRouterMode
    // quasar.conf.js -> build -> publicPath
    history: createHistory(import.meta.env.QUASAR_VUE_ROUTER_BASE)
  });

  Router.beforeEach((to) => {
    const access = sessionStorage.getItem('eatery_access');
    const role = sessionStorage.getItem('eatery_role');

    if (to.path === '/' && access && (role === 'buyer' || role === 'vendor')) {
      return { name: role };
    }

    const requiredRole = to.path === '/buyer' || to.path.startsWith('/buyer/')
      ? 'buyer'
      : to.path === '/vendor' || to.path.startsWith('/vendor/')
        ? 'vendor'
        : null;
    if (requiredRole) {
      if (!access) {
        return { name: 'login' };
      }
      if (role !== requiredRole) {
        return { name: role === 'buyer' || role === 'vendor' ? role : 'login' };
      }
    }
  });

  return Router;
});
