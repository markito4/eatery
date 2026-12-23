<template>
  <q-page class="buyer-cart-page">
    <div class="cart-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">YOUR ORDER</p>
          <h1>Your cart</h1>
          <p class="page-subtitle">Review your selections before placing a pickup order.</p>
        </div>
        <q-btn
          flat
          color="primary"
          icon="restaurant_menu"
          label="Continue browsing"
          :to="{ name: 'buyer-menu' }"
          no-caps
        />
      </div>

      <q-banner v-if="errorMessage && cart" class="cart-error" rounded role="alert">
        {{ errorMessage }}
        <template #action>
          <q-btn flat label="Refresh cart" no-caps @click="loadCart" />
        </template>
      </q-banner>

      <div v-if="loading" class="page-state">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading your cart...</p>
      </div>
      <div v-else-if="placedOrder" class="order-confirmation">
        <div class="confirmation-icon"><q-icon name="check" /></div>
        <p class="eyebrow">ORDER PLACED</p>
        <h2>Thanks, {{ firstName }}!</h2>
        <p class="confirmation-copy">
          Order #{{ placedOrder.id }} has been sent to the eatery for acceptance.
        </p>
        <div class="confirmation-summary">
          <div
            v-for="item in placedOrder.items"
            :key="item.id"
            class="confirmation-line"
          >
            <span>{{ item.quantity }} x {{ item.name }}</span>
            <strong>GHS {{ Number(item.line_total).toFixed(2) }}</strong>
          </div>
          <div class="confirmation-total">
            <span>Order total</span>
            <strong>GHS {{ Number(placedOrder.total).toFixed(2) }}</strong>
          </div>
        </div>
        <q-badge color="secondary" text-color="primary" label="Pending vendor acceptance" />
        <q-btn
          class="confirmation-button"
          color="primary"
          label="Back to menu"
          :to="{ name: 'buyer-menu' }"
          no-caps
        />
      </div>
      <div v-else-if="!cart && errorMessage" class="empty-state" role="alert">
        <div class="empty-icon"><q-icon name="cloud_off" /></div>
        <h2>We couldn't load your cart</h2>
        <p>{{ errorMessage }}</p>
        <q-btn color="primary" label="Try again" no-caps @click="loadCart" />
      </div>
      <div v-else-if="cart && cart.items.length === 0" class="empty-state">
        <div class="empty-icon"><q-icon name="shopping_bag" /></div>
        <h2>Your cart is waiting for something good</h2>
        <p>Browse the menu and add a meal to get started.</p>
        <q-btn
          color="primary"
          icon="restaurant_menu"
          label="Explore the menu"
          :to="{ name: 'buyer-menu' }"
          no-caps
        />
      </div>
      <div v-else-if="cart" class="cart-layout">
        <section class="cart-items" aria-label="Items in your cart">
          <article
            v-for="item in cart.items"
            :key="item.id"
            class="cart-item-card"
          >
            <img
              v-if="item.food_item.image"
              class="cart-item-image"
              :src="item.food_item.image"
              :alt="item.food_item.name"
            />
            <div v-else class="cart-item-image cart-image-placeholder" aria-hidden="true">
              <q-icon name="restaurant" />
            </div>
            <div class="cart-item-details">
              <span class="food-category">{{ item.food_item.category.name }}</span>
              <h2>{{ item.food_item.name }}</h2>
              <strong class="unit-price">
                GHS {{ Number(item.food_item.price).toFixed(2) }} each
              </strong>
              <q-badge
                v-if="!item.food_item.is_available"
                class="unavailable-badge"
                color="negative"
                label="No longer available"
              />
              <div class="quantity-controls" aria-label="Food quantity">
                <q-btn
                  round
                  dense
                  flat
                  icon="remove"
                  :aria-label="`Decrease ${item.food_item.name} quantity`"
                  :disable="itemBusyId !== null || item.quantity <= 1 || !item.food_item.is_available"
                  @click="updateQuantity(item, item.quantity - 1)"
                />
                <span aria-live="polite">{{ item.quantity }}</span>
                <q-btn
                  round
                  dense
                  flat
                  icon="add"
                  :aria-label="`Increase ${item.food_item.name} quantity`"
                  :disable="itemBusyId !== null || item.quantity >= 99 || !item.food_item.is_available"
                  @click="updateQuantity(item, item.quantity + 1)"
                />
              </div>
            </div>
            <div class="cart-item-end">
              <strong class="line-total">
                GHS {{ Number(item.line_total).toFixed(2) }}
              </strong>
              <q-btn
                flat
                round
                color="negative"
                icon="delete_outline"
                :aria-label="`Remove ${item.food_item.name} from cart`"
                :loading="itemBusyId === item.id"
                :disable="itemBusyId !== null && itemBusyId !== item.id"
                @click="removeItem(item)"
              />
            </div>
          </article>
        </section>

        <aside class="summary-card" aria-label="Order summary">
          <p class="eyebrow">ORDER SUMMARY</p>
          <h2>Pickup order</h2>
          <div class="summary-row">
            <span>Items ({{ cart.item_count }})</span>
            <strong>GHS {{ Number(cart.subtotal).toFixed(2) }}</strong>
          </div>
          <div class="summary-row">
            <span>Collection</span>
            <strong>At the eatery</strong>
          </div>
          <div class="summary-total">
            <span>Total</span>
            <strong>GHS {{ Number(cart.subtotal).toFixed(2) }}</strong>
          </div>
          <p class="payment-note">No online payment is collected at checkout.</p>
          <q-btn
            class="checkout-button"
            color="primary"
            icon="check_circle_outline"
            label="Place pickup order"
            :loading="placingOrder"
            :disable="placingOrder || itemBusyId !== null || !allItemsAvailable"
            no-caps
            @click="checkoutDialog = true"
          />
          <p v-if="!allItemsAvailable" class="availability-note">
            Remove unavailable food before checking out.
          </p>
        </aside>
      </div>
    </div>

    <q-dialog v-model="checkoutDialog" :persistent="placingOrder">
      <q-card class="checkout-dialog">
        <q-card-section>
          <div class="dialog-icon"><q-icon name="shopping_bag" /></div>
          <h2>Place this pickup order?</h2>
          <p>
            Your order will be sent to the eatery for acceptance. Payment is not
            collected online.
          </p>
          <q-banner
            v-if="errorMessage"
            class="cart-error checkout-error"
            rounded
            role="alert"
          >
            {{ errorMessage }}
          </q-banner>
          <div class="dialog-total">
            <span>Total</span>
            <strong>GHS {{ Number(cart?.subtotal ?? 0).toFixed(2) }}</strong>
          </div>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn
            flat
            label="Keep reviewing"
            no-caps
            :disable="placingOrder"
            @click="checkoutDialog = false"
          />
          <q-btn
            color="primary"
            label="Confirm order"
            no-caps
            :loading="placingOrder"
            @click="placeOrder"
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
  checkoutCart,
  fetchCart,
  removeCartItem,
  updateCartItem,
  type CartItem,
  type PlacedOrder,
  type ShoppingCart,
} from '@/services/menu';

const props = defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const cart = ref<ShoppingCart | null>(null);
const placedOrder = ref<PlacedOrder | null>(null);
const loading = ref(true);
const placingOrder = ref(false);
const checkoutDialog = ref(false);
const itemBusyId = ref<number | null>(null);
const errorMessage = ref('');

const firstName = computed(() => {
  const name = props.account.display_name.trim();
  return /^[+0-9]/.test(name) ? 'there' : name.split(/\s+/)[0] || 'there';
});
const allItemsAvailable = computed(
  () => cart.value?.items.every((item) => item.food_item.is_available) ?? false,
);

async function showRequestError(reason: unknown, fallback: string) {
  if (reason instanceof SessionExpiredError) {
    clearSession();
    await router.replace({ name: 'login' });
    return;
  }
  errorMessage.value = reason instanceof Error ? reason.message : fallback;
}

async function loadCart() {
  loading.value = true;
  errorMessage.value = '';
  try {
    cart.value = await fetchCart();
  } catch (reason) {
    await showRequestError(reason, 'Your cart could not be loaded.');
  } finally {
    loading.value = false;
  }
}

async function updateQuantity(item: CartItem, quantity: number) {
  itemBusyId.value = item.id;
  errorMessage.value = '';
  try {
    cart.value = await updateCartItem(item.id, quantity);
  } catch (reason) {
    await showRequestError(reason, 'The quantity could not be updated.');
  } finally {
    itemBusyId.value = null;
  }
}

async function removeItem(item: CartItem) {
  itemBusyId.value = item.id;
  errorMessage.value = '';
  try {
    await removeCartItem(item.id);
    await loadCart();
    $q.notify({
      type: 'positive',
      message: `${item.food_item.name} removed from your cart.`,
      position: 'top',
    });
  } catch (reason) {
    await showRequestError(reason, 'The item could not be removed.');
  } finally {
    itemBusyId.value = null;
  }
}

async function placeOrder() {
  placingOrder.value = true;
  errorMessage.value = '';
  try {
    placedOrder.value = await checkoutCart();
    checkoutDialog.value = false;
    $q.notify({
      type: 'positive',
      message: 'Your pickup order has been sent to the eatery.',
      position: 'top',
    });
  } catch (reason) {
    await showRequestError(reason, 'Your order could not be placed.');
  } finally {
    placingOrder.value = false;
  }
}

onMounted(loadCart);
</script>

<style scoped>
.buyer-cart-page {
  min-height: calc(100vh - 68px);
  background: #f5f6f2;
}

.cart-content {
  width: min(100%, 1160px);
  margin: 0 auto;
  padding: 34px 34px 50px;
}

.page-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 25px;
}

.eyebrow {
  margin: 0 0 7px;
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
  margin: 7px 0 0;
  color: #78847c;
  font-size: 13px;
}

.cart-error {
  margin-bottom: 16px;
  background: #fff0ed;
  color: #9c3024;
}

.checkout-error {
  margin: 15px 0 0;
  font-size: 12px;
}

.page-state,
.empty-state,
.order-confirmation {
  display: flex;
  min-height: 280px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 30px;
  border: 1px solid #e7ebe5;
  border-radius: 17px;
  background: #fff;
  color: #7b8980;
  text-align: center;
}

.page-state p {
  margin: 12px 0 0;
}

.empty-icon,
.confirmation-icon {
  display: grid;
  width: 54px;
  height: 54px;
  place-items: center;
  border-radius: 17px;
  background: #eaf1eb;
  color: #286347;
  font-size: 27px;
}

.empty-state h2,
.order-confirmation h2 {
  margin: 15px 0 7px;
  color: #304238;
  font-size: 20px;
}

.empty-state p {
  max-width: 430px;
  margin: 0 0 17px;
  font-size: 13px;
  line-height: 1.6;
}

.cart-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 315px;
  align-items: start;
  gap: 20px;
}

.cart-items {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cart-item-card {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 16px;
  padding: 15px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.cart-item-image {
  width: 104px;
  height: 104px;
  flex: 0 0 auto;
  border-radius: 12px;
  object-fit: cover;
}

.cart-image-placeholder {
  display: grid;
  place-items: center;
  background: #edf1eb;
  color: #83a08c;
  font-size: 34px;
}

.cart-item-details {
  min-width: 0;
  flex: 1;
}

.food-category {
  color: #7d8b81;
  font-size: 10px;
}

.cart-item-details h2 {
  overflow: hidden;
  margin: 5px 0;
  color: #2f4036;
  font-size: 16px;
  font-weight: 650;
  text-overflow: ellipsis;
}

.unit-price {
  display: block;
  color: #286347;
  font-size: 12px;
}

.unavailable-badge {
  margin-top: 7px;
}

.quantity-controls {
  display: flex;
  width: fit-content;
  align-items: center;
  gap: 9px;
  margin-top: 8px;
  border: 1px solid #e7ebe5;
  border-radius: 22px;
}

.quantity-controls span {
  min-width: 17px;
  color: #34443a;
  font-size: 13px;
  text-align: center;
}

.cart-item-end {
  display: flex;
  min-width: 95px;
  flex-direction: column;
  align-items: flex-end;
  justify-content: space-between;
  align-self: stretch;
}

.line-total {
  margin-top: 5px;
  color: #304238;
  font-size: 14px;
  white-space: nowrap;
}

.summary-card {
  padding: 21px;
  border: 1px solid #e7ebe5;
  border-radius: 16px;
  background: #fff;
}

.summary-card h2 {
  margin: 0 0 17px;
  color: #304238;
  font-size: 18px;
}

.summary-row,
.summary-total,
.confirmation-line,
.confirmation-total,
.dialog-total {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.summary-row {
  margin: 13px 0;
  color: #758078;
  font-size: 12px;
}

.summary-row strong {
  color: #35473c;
  font-size: 12px;
  text-align: right;
}

.summary-total {
  margin-top: 17px;
  padding-top: 16px;
  border-top: 1px solid #e8ebe6;
  color: #304238;
  font-size: 14px;
}

.summary-total strong {
  color: #286347;
  font-size: 18px;
}

.payment-note,
.availability-note {
  margin: 14px 0;
  color: #7d8981;
  font-size: 11px;
  line-height: 1.5;
}

.availability-note {
  color: #a94737;
}

.checkout-button,
.confirmation-button {
  width: 100%;
  min-height: 44px;
  border-radius: 10px;
}

.order-confirmation {
  max-width: 620px;
  margin: 0 auto;
}

.confirmation-icon {
  margin-bottom: 17px;
  background: #e3f2e7;
  color: #2f7650;
}

.order-confirmation .eyebrow {
  margin: 0;
}

.confirmation-copy {
  max-width: 450px;
  margin: 0 0 15px;
  color: #78847c;
  font-size: 13px;
  line-height: 1.6;
}

.confirmation-summary {
  width: min(100%, 420px);
  margin: 8px 0 17px;
  padding: 15px;
  border: 1px solid #e7ebe5;
  border-radius: 12px;
  color: #526057;
  text-align: left;
}

.confirmation-line {
  padding: 6px 0;
  font-size: 12px;
}

.confirmation-line strong {
  color: #35473c;
  white-space: nowrap;
}

.confirmation-total {
  margin-top: 9px;
  padding-top: 12px;
  border-top: 1px solid #e8ebe6;
  color: #304238;
  font-size: 13px;
}

.confirmation-total strong {
  color: #286347;
  font-size: 16px;
}

.confirmation-button {
  width: auto;
  margin-top: 20px;
  padding: 0 20px;
}

.checkout-dialog {
  width: min(100%, 430px);
  padding: 8px;
  border-radius: 17px;
}

.dialog-icon {
  display: grid;
  width: 42px;
  height: 42px;
  place-items: center;
  border-radius: 13px;
  background: #eaf1eb;
  color: #286347;
  font-size: 22px;
}

.checkout-dialog h2 {
  margin: 15px 0 7px;
  color: #304238;
  font-size: 19px;
}

.checkout-dialog p {
  margin: 0;
  color: #78847c;
  font-size: 13px;
  line-height: 1.55;
}

.dialog-total {
  margin-top: 17px;
  padding-top: 15px;
  border-top: 1px solid #e8ebe6;
  color: #304238;
}

.dialog-total strong {
  color: #286347;
  font-size: 17px;
}

@media (max-width: 850px) {
  .cart-layout {
    grid-template-columns: minmax(0, 1fr) 270px;
    gap: 13px;
  }

  .cart-item-card {
    gap: 11px;
    padding: 12px;
  }

  .cart-item-image {
    width: 82px;
    height: 82px;
  }

  .cart-item-end {
    min-width: 78px;
  }
}

@media (max-width: 700px) {
  .cart-content {
    padding: 25px 17px 35px;
  }

  .cart-layout {
    grid-template-columns: 1fr;
  }

  .summary-card {
    order: -1;
  }
}

@media (max-width: 480px) {
  .page-heading {
    align-items: flex-start;
    flex-direction: column;
  }

  .cart-item-card {
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .cart-item-image {
    width: 76px;
    height: 76px;
  }

  .cart-item-details {
    flex: 1 1 calc(100% - 100px);
  }

  .cart-item-end {
    width: 100%;
    min-height: 35px;
    flex-direction: row;
    align-items: center;
  }

  .line-total {
    margin-left: auto;
  }
}
</style>
