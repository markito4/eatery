<template>
  <q-page class="dashboard-page q-pa-lg">
    <div class="page-heading">
      <div>
        <p class="eyebrow">YOUR EATERY</p>
        <h1>Welcome, {{ firstName }}</h1>
        <p class="page-subtitle">A little something delicious is just around the corner.</p>
      </div>
    </div>

    <section v-if="carouselItems.length" class="food-carousel" aria-label="Today's available food">
      <div class="food-carousel-frame">
        <div
          ref="foodTrack"
          class="food-carousel-track"
          tabindex="0"
          @scroll="updateActiveFoodIndex"
          @keydown.left.prevent="scrollFoodCards(-1)"
          @keydown.right.prevent="scrollFoodCards(1)"
        >
          <article v-for="food in carouselItems" :key="food.id" class="food-slide-card">
            <div class="food-slide-copy">
              <p class="panel-eyebrow">TODAY'S MENU</p>
              <span class="food-slide-category">{{ food.category.name }}</span>
              <h2>{{ food.name }}</h2>
              <p class="food-slide-description">
                {{ food.description || 'Freshly prepared at the eatery.' }}
              </p>
              <strong class="food-slide-price">GHS {{ Number(food.price).toFixed(2) }}</strong>
              <q-btn
                class="menu-button order-now-button"
                text-color="white"
                icon="shopping_bag"
                label="Order Now"
                :loading="addingFoodId === food.id"
                :disable="addingFoodId !== null"
                no-caps
                @click="addToCart(food)"
              />
            </div>
            <img v-if="food.image" class="food-slide-image" :src="food.image" :alt="food.name" />
            <div v-else class="food-slide-image-placeholder" aria-hidden="true">
              <q-icon name="restaurant" />
            </div>
          </article>
        </div>
        <template v-if="carouselItems.length > 1">
          <q-btn
            class="food-carousel-arrow food-carousel-arrow-left"
            round
            dense
            color="white"
            text-color="primary"
            icon="chevron_left"
            aria-label="Previous food"
            @click="scrollFoodCards(-1)"
          />
          <q-btn
            class="food-carousel-arrow food-carousel-arrow-right"
            round
            dense
            color="white"
            text-color="primary"
            icon="chevron_right"
            aria-label="Next food"
            @click="scrollFoodCards(1)"
          />
        </template>
      </div>
      <div
        v-if="carouselItems.length > 1"
        class="food-carousel-pagination"
        aria-label="Food slides"
      >
        <button
          v-for="(food, index) in carouselItems"
          :key="food.id"
          type="button"
          class="food-carousel-dot"
          :class="{ active: activeFoodIndex === index }"
          :aria-label="`Show ${food.name}`"
          :aria-current="activeFoodIndex === index ? 'true' : undefined"
          @click="goToFoodCard(index)"
        />
      </div>
    </section>
    <div class="section-heading">
      <div>
        <p class="eyebrow">YOUR ACTIVITY</p>
        <h2>At a glance</h2>
      </div>
    </div>

    <div class="activity-grid">
      <article class="activity-card">
        <div class="activity-icon icon-orders"><q-icon name="receipt_long" /></div>
        <div>
          <span class="activity-label">Your orders</span>
          <strong>Track pickup orders</strong>
          <small>View history and live status</small>
          <q-btn
            flat
            dense
            color="primary"
            label="View my orders"
            :to="{ name: 'buyer-orders' }"
            no-caps
          />
        </div>
      </article>
      <article class="activity-card">
        <div class="activity-icon icon-messages"><q-icon name="chat_bubble_outline" /></div>
        <div>
          <span class="activity-label">Messages</span>
          <strong>Chat with the vendor</strong>
          <small>Chat directly with the vendor</small>
          <q-btn
            flat
            dense
            color="primary"
            label="Open messages"
            :to="{ name: 'buyer-messages' }"
            no-caps
          />
        </div>
      </article>
    </div>

    <section class="sms-preference-card">
      <div class="sms-preference-copy">
        <p class="eyebrow">ORDER UPDATES</p>
        <h2>Get order updates by SMS</h2>
        <p>
          Receive a text when your order is confirmed, its status changes, or it is ready for
          collection. You can turn this off at any time.
        </p>
      </div>
      <q-toggle
        :model-value="smsOrderUpdatesEnabled"
        :disable="smsPreferenceUpdating"
        color="primary"
        label="Send me order updates"
        @update:model-value="updateSmsPreference"
      />
    </section>

    <section class="next-step-card">
      <div class="next-step-icon"><q-icon name="restaurant_menu" /></div>
      <div class="next-step-copy">
        <p class="eyebrow">UP NEXT</p>
        <h2>Your order journey is ready</h2>
        <p>Browse the menu, place a pickup order, and follow it from acceptance to collection.</p>
      </div>
      <q-badge color="primary" text-color="white" label="Phase 7" />
    </section>
  </q-page>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useQuasar } from 'quasar';
import { useRouter } from 'vue-router';
import {
  clearSession,
  SessionExpiredError,
  updateSMSOrderPreference,
  type CurrentAccount,
} from '@/services/auth';
import { addCartItem, fetchFoodItems, type FoodItem } from '@/services/menu';

const props = defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const foodItems = ref<FoodItem[]>([]);
const foodTrack = ref<HTMLElement | null>(null);
const activeFoodIndex = ref(0);
const addingFoodId = ref<number | null>(null);
const smsOrderUpdatesEnabled = ref(props.account.sms_order_updates_enabled);
const smsPreferenceUpdating = ref(false);
let foodCarouselTimer: number | undefined;
const firstName = computed(() => {
  const name = props.account.display_name.trim();
  return /^[+0-9]/.test(name) ? 'there' : name.split(/\s+/)[0] || 'there';
});
const carouselItems = computed(() => foodItems.value);

function getFoodCardStep(track: HTMLElement) {
  const firstCard = track.querySelector<HTMLElement>('.food-slide-card');
  if (!firstCard) return 0;

  const gap = Number.parseFloat(window.getComputedStyle(track).columnGap) || 0;
  return firstCard.offsetWidth + gap;
}

function updateActiveFoodIndex() {
  const track = foodTrack.value;
  if (!track) return;

  const step = getFoodCardStep(track);
  if (step <= 0) return;

  activeFoodIndex.value = Math.min(
    Math.round(track.scrollLeft / step),
    carouselItems.value.length - 1,
  );
}

function goToFoodCard(index: number) {
  const track = foodTrack.value;
  if (!track) return;

  const step = getFoodCardStep(track);
  if (step <= 0) return;

  track.scrollTo({
    left: Math.min(index * step, track.scrollWidth - track.clientWidth),
    behavior: 'smooth',
  });
}

function scrollFoodCards(direction: number) {
  const track = foodTrack.value;
  if (!track) return;

  const step = getFoodCardStep(track);
  if (step <= 0) return;
  const maxScroll = track.scrollWidth - track.clientWidth;
  const atStart = track.scrollLeft <= 2;
  const atEnd = track.scrollLeft >= maxScroll - 2;

  if (direction > 0 && atEnd) {
    track.scrollTo({ left: 0, behavior: 'smooth' });
  } else if (direction < 0 && atStart) {
    track.scrollTo({ left: maxScroll, behavior: 'smooth' });
  } else {
    track.scrollBy({ left: direction * step, behavior: 'smooth' });
  }
}

async function updateSmsPreference(enabled: boolean | string | number) {
  if (typeof enabled !== 'boolean' || smsPreferenceUpdating.value) return;

  smsPreferenceUpdating.value = true;
  try {
    smsOrderUpdatesEnabled.value = await updateSMSOrderPreference(enabled);
    $q.notify({
      type: 'positive',
      message: enabled
        ? 'Order SMS updates are now enabled.'
        : 'Order SMS updates are now disabled.',
      position: 'top',
    });
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    $q.notify({
      type: 'negative',
      message:
        reason instanceof Error ? reason.message : 'Your SMS preference could not be updated.',
      position: 'top',
    });
  } finally {
    smsPreferenceUpdating.value = false;
  }
}

async function addToCart(food: FoodItem) {
  if (addingFoodId.value !== null) return;

  addingFoodId.value = food.id;
  try {
    await addCartItem(food.id);
    $q.notify({
      type: 'positive',
      message: `${food.name} added to your cart.`,
      position: 'top',
    });
    await router.push({ name: 'buyer-cart' });
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    $q.notify({
      type: 'negative',
      message: reason instanceof Error ? reason.message : 'The item could not be added.',
      position: 'top',
    });
  } finally {
    addingFoodId.value = null;
  }
}

async function loadMenu() {
  try {
    foodItems.value = await fetchFoodItems();
    if (foodTrack.value) foodTrack.value.scrollLeft = 0;
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    $q.notify({
      type: 'negative',
      message: reason instanceof Error ? reason.message : 'The menu could not be loaded.',
      position: 'top',
    });
  }
}

onMounted(() => {
  void loadMenu();
  foodCarouselTimer = window.setInterval(() => scrollFoodCards(1), 6000);
});

onBeforeUnmount(() => {
  if (foodCarouselTimer !== undefined) window.clearInterval(foodCarouselTimer);
});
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
  margin-bottom: 26px;
}

.eyebrow,
.panel-eyebrow {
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

.food-carousel {
  position: relative;
}

.food-carousel-frame {
  position: relative;
  height: clamp(280px, 30vw, 360px);
  overflow: hidden;
  border-radius: 20px;
}

.food-carousel-track {
  display: flex;
  height: 100%;
  gap: 16px;
  overflow-x: auto;
  scroll-behavior: smooth;
  scroll-snap-type: x mandatory;
  scrollbar-width: none;
}

.food-carousel-track::-webkit-scrollbar {
  display: none;
}

.food-slide-card {
  display: grid;
  min-width: 0;
  flex: 0 0 84%;
  grid-template-columns: minmax(0, 1fr) 40%;
  overflow: hidden;
  border: 1px solid #cfbd9b;
  border-radius: 20px;
  background: #fff7e8;
  box-shadow: 0 10px 28px rgba(34, 47, 38, 0.08);
  scroll-snap-align: start;
}

.food-slide-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  overflow: hidden;
  padding: clamp(18px, 3vw, 34px);
}

.food-slide-copy .panel-eyebrow {
  margin-bottom: 5px;
}

.food-slide-category {
  color: #78847c;
  font-size: 11px;
}

.food-slide-copy h2 {
  overflow: hidden;
  max-width: 100%;
  margin: 4px 0 0;
  color: #24372d;
  font-size: clamp(22px, 3vw, 30px);
  font-weight: 700;
  letter-spacing: -0.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.food-slide-description {
  display: -webkit-box;
  overflow: hidden;
  margin: 7px 0 9px;
  color: #68756d;
  font-size: 13px;
  line-height: 1.5;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.food-slide-price {
  margin-bottom: 12px;
  color: #286347;
  font-size: 14px;
}

.food-slide-image,
.food-slide-image-placeholder {
  width: 100%;
  height: 100%;
}

.food-slide-image {
  object-fit: cover;
}

.food-slide-image-placeholder {
  display: grid;
  place-items: center;
  background: #efe3cc;
  color: #83a08c;
  font-size: 56px;
}

.food-carousel-arrow {
  position: absolute;
  z-index: 1;
  top: 50%;
  transform: translateY(-50%);
  box-shadow: 0 3px 12px rgba(34, 47, 38, 0.18);
}

.food-carousel-arrow-left {
  left: 10px;
}

.food-carousel-arrow-right {
  right: 10px;
}

.food-carousel-pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 12px;
}

.food-carousel-dot {
  width: 10px;
  height: 8px;
  padding: 0;
  border: 0;
  border-radius: 999px;
  background: #b7c5bb;
  cursor: pointer;
  transition:
    width 180ms ease,
    background-color 180ms ease;
}

.food-carousel-dot.active {
  width: 24px;
  background: #286347;
}

.food-carousel-dot:focus-visible {
  outline: 2px solid #286347;
  outline-offset: 3px;
}

.food-carousel-track:focus-visible {
  outline: 2px solid #286347;
  outline-offset: 3px;
}

.panel-eyebrow {
  color: #415b4b;
}

.menu-button {
  min-height: 42px;
  border-radius: 10px;
  font-weight: 650;
}

.order-now-button {
  background-color: #286347;
}

.section-heading {
  display: flex;
  align-items: end;
  justify-content: space-between;
  margin: 32px 0 15px;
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

.activity-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.activity-card {
  display: flex;
  align-items: center;
  gap: 15px;
  min-height: 112px;
  padding: 19px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.activity-icon,
.next-step-icon {
  display: grid;
  width: 44px;
  height: 44px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 13px;
  font-size: 21px;
}

.icon-orders {
  background: #f7eee2;
  color: #9b653d;
}

.icon-messages {
  background: #e8f1e9;
  color: #286347;
}

.activity-card > div:last-child {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.activity-label {
  color: #738077;
  font-size: 12px;
}

.activity-card strong {
  color: #304238;
  font-size: 14px;
}

.activity-card small {
  color: #89938c;
  font-size: 11px;
}

.next-step-card {
  display: flex;
  align-items: center;
  gap: 17px;
  margin-top: 18px;
  padding: 22px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.sms-preference-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-top: 18px;
  padding: 22px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.sms-preference-copy {
  max-width: 620px;
}

.sms-preference-copy .eyebrow {
  margin-bottom: 4px;
}

.sms-preference-copy h2 {
  margin: 0;
  color: #304238;
  font-size: 15px;
  font-weight: 650;
}

.sms-preference-copy p:last-child {
  margin: 5px 0 0;
  color: #7c877f;
  font-size: 12px;
  line-height: 1.5;
}

.next-step-icon {
  width: 49px;
  height: 49px;
  background: #e8f1e9;
  color: #286347;
  font-size: 24px;
}

.next-step-copy {
  flex: 1;
}

.next-step-copy .eyebrow {
  margin-bottom: 4px;
}

.next-step-copy h2 {
  margin: 0;
  color: #304238;
  font-size: 15px;
  font-weight: 650;
}

.next-step-copy p:last-child {
  margin: 5px 0 0;
  color: #7c877f;
  font-size: 12px;
  line-height: 1.5;
}

@media (max-width: 700px) {
  .dashboard-page {
    padding: 25px 17px 30px;
  }

  .page-heading {
    align-items: start;
  }

  .food-carousel-frame {
    height: 300px;
  }

  .food-slide-card {
    flex-basis: 86%;
    grid-template-columns: minmax(0, 1fr) 38%;
  }

  .food-slide-copy {
    padding: 18px 16px;
  }

  .activity-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 420px) {
  .page-heading {
    display: block;
  }

  .food-carousel-frame {
    height: 310px;
  }

  .food-slide-card {
    flex-basis: 86%;
    grid-template-columns: minmax(0, 1fr) 35%;
  }

  .food-slide-copy {
    padding: 14px 12px;
  }

  .food-slide-copy h2 {
    font-size: 19px;
  }

  .food-slide-copy .menu-button {
    min-height: 36px;
    font-size: 12px;
  }

  .food-slide-description {
    margin: 5px 0 7px;
  }

  .next-step-card {
    flex-wrap: wrap;
    padding: 18px;
  }

  .sms-preference-card {
    align-items: flex-start;
    flex-direction: column;
    padding: 18px;
  }
}
</style>
