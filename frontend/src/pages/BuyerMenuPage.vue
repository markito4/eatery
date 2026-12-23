<template>
  <q-page class="buyer-menu-page">
    <div class="menu-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">THE EATERY MENU</p>
          <h1>Find something delicious</h1>
          <p class="page-subtitle">Welcome, {{ firstName }}. Browse what's available today.</p>
        </div>
        <q-btn
          color="white"
          text-color="primary"
          icon="shopping_bag"
          label="View cart"
          :to="{ name: 'buyer-cart' }"
          no-caps
        />
      </div>

      <section class="filter-panel" aria-label="Search and filter food">
        <q-input
          v-model.trim="searchTerm"
          class="search-input"
          outlined
          dense
          type="search"
          label="Search food"
          placeholder="Try jollof, tilapia, snacks..."
          aria-label="Search menu items"
        >
          <template #prepend>
            <q-icon name="search" color="grey-6" />
          </template>
        </q-input>
        <q-select
          v-model="selectedCategory"
          class="category-select"
          outlined
          dense
          emit-value
          map-options
          option-label="name"
          option-value="id"
          :options="categoryOptions"
          label="Category"
          aria-label="Filter by food category"
        />
        <q-btn
          v-if="hasFilters"
          flat
          color="primary"
          icon="filter_alt_off"
          label="Clear filters"
          no-caps
          @click="clearFilters"
        />
      </section>

      <div class="results-heading">
        <div>
          <h2>{{ selectedCategoryName }}</h2>
          <p v-if="!loading">
            {{ filteredItems.length }}
            {{ filteredItems.length === 1 ? 'meal' : 'meals' }} available
          </p>
        </div>
        <q-badge v-if="!loading" color="grey-3" text-color="grey-8">
          {{ foodItems.length }} available
        </q-badge>
      </div>

      <div v-if="loading" class="menu-loading">
        <q-spinner-dots size="42px" color="primary" />
        <p>Loading available food...</p>
      </div>
      <div v-else-if="errorMessage" class="empty-menu menu-error" role="alert">
        <div class="empty-icon"><q-icon name="cloud_off" /></div>
        <h2>We couldn't load the menu</h2>
        <p>{{ errorMessage }}</p>
        <q-btn color="primary" label="Try again" no-caps @click="loadMenu" />
      </div>
      <div v-else-if="foodItems.length === 0" class="empty-menu">
        <div class="empty-icon"><q-icon name="restaurant_menu" /></div>
        <h2>No food is available right now</h2>
        <p>The vendor has not listed any available meals yet. Please check back soon.</p>
      </div>
      <div v-else-if="filteredItems.length === 0" class="empty-menu">
        <div class="empty-icon"><q-icon name="search_off" /></div>
        <h2>No matching meals</h2>
        <p>Try a different search or choose another category.</p>
        <q-btn color="primary" label="Clear filters" no-caps @click="clearFilters" />
      </div>
      <div v-else class="food-grid">
        <article v-for="food in filteredItems" :key="food.id" class="food-card">
          <div class="food-image-wrap">
            <img v-if="food.image" :src="food.image" :alt="food.name" />
            <div v-else class="food-image-placeholder" aria-hidden="true">
              <q-icon name="restaurant" />
            </div>
          </div>
          <div class="food-details">
            <div class="food-title-row">
              <div>
                <span class="food-category">{{ food.category.name }}</span>
                <h3>{{ food.name }}</h3>
              </div>
              <strong class="food-price">GHS {{ Number(food.price).toFixed(2) }}</strong>
            </div>
            <p class="food-description">
              {{ food.description || 'Freshly prepared at the eatery.' }}
            </p>
            <q-btn
              class="cart-button"
              color="primary"
              icon="add_shopping_cart"
              label="Place Order"
              :loading="addingFoodIds.has(food.id)"
              :disable="addingFoodIds.has(food.id)"
              no-caps
              :aria-label="`Place an order with ${food.name}`"
              @click="addToCart(food)"
            />
          </div>
        </article>
      </div>
    </div>
  </q-page>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useQuasar } from 'quasar';
import { useRouter } from 'vue-router';

import { clearSession, SessionExpiredError, type CurrentAccount } from '@/services/auth';
import {
  addCartItem,
  fetchCategories,
  fetchFoodItems,
  type Category,
  type FoodItem,
} from '@/services/menu';

const props = defineProps<{ account: CurrentAccount }>();
const $q = useQuasar();
const router = useRouter();
const categories = ref<Category[]>([]);
const foodItems = ref<FoodItem[]>([]);
const loading = ref(true);
const errorMessage = ref('');
const searchTerm = ref('');
const selectedCategory = ref(0);
const addingFoodIds = ref(new Set<number>());

const firstName = computed(() => {
  const name = props.account.display_name.trim();
  return /^[+0-9]/.test(name) ? 'there' : name.split(/\s+/)[0] || 'there';
});
const categoryOptions = computed(() => [
  { id: 0, name: 'All categories' },
  ...categories.value.map(({ id, name }) => ({ id, name })),
]);
const selectedCategoryName = computed(
  () =>
    categoryOptions.value.find((option) => option.id === selectedCategory.value)?.name ??
    'Available food',
);
const hasFilters = computed(
  () => searchTerm.value.trim().length > 0 || selectedCategory.value !== 0,
);
const filteredItems = computed(() => {
  const search = searchTerm.value.trim().toLowerCase();
  return foodItems.value.filter((food) => {
    const matchesCategory =
      selectedCategory.value === 0 || food.category.id === selectedCategory.value;
    const matchesSearch =
      search.length === 0 ||
      `${food.name} ${food.description} ${food.category.name}`.toLowerCase().includes(search);
    return matchesCategory && matchesSearch;
  });
});

async function loadMenu() {
  loading.value = true;
  errorMessage.value = '';
  try {
    const [categoryList, foodList] = await Promise.all([fetchCategories(), fetchFoodItems()]);
    categories.value = categoryList;
    foodItems.value = foodList;
  } catch (reason) {
    if (reason instanceof SessionExpiredError) {
      clearSession();
      await router.replace({ name: 'login' });
      return;
    }
    errorMessage.value = reason instanceof Error ? reason.message : 'The menu could not be loaded.';
  } finally {
    loading.value = false;
  }
}

async function addToCart(food: FoodItem) {
  if (addingFoodIds.value.has(food.id)) return;

  addingFoodIds.value = new Set(addingFoodIds.value).add(food.id);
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
    const updatedIds = new Set(addingFoodIds.value);
    updatedIds.delete(food.id);
    addingFoodIds.value = updatedIds;
  }
}

function clearFilters() {
  searchTerm.value = '';
  selectedCategory.value = 0;
}

onMounted(loadMenu);
</script>

<style scoped>
.buyer-menu-page {
  min-height: calc(100vh - 68px);
  background: #f5f6f2;
}

.menu-content {
  width: min(100%, 1160px);
  margin: 0 auto;
  padding: 34px 34px 50px;
}

.page-heading,
.results-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}

.page-heading {
  margin-bottom: 23px;
}

.eyebrow {
  margin: 0 0 6px;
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

.page-subtitle,
.results-heading p {
  margin: 7px 0 0;
  color: #78847c;
  font-size: 13px;
}

.filter-panel {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 15px;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.search-input {
  flex: 1;
}

.category-select {
  width: 235px;
}

.results-heading {
  margin: 27px 0 15px;
}

.results-heading h2 {
  margin: 0;
  color: #2c3d33;
  font-size: 19px;
  font-weight: 650;
}

.menu-loading,
.empty-menu {
  display: flex;
  min-height: 260px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 28px;
  border: 1px dashed #dce2da;
  border-radius: 16px;
  background: #fff;
  color: #809087;
  text-align: center;
}

.menu-error {
  border-color: #f0d7d2;
  background: #fff8f6;
}

.menu-error .empty-icon {
  background: #ffebe6;
  color: #a94737;
}

.menu-loading p {
  margin: 10px 0 0;
}

.empty-icon {
  display: grid;
  width: 50px;
  height: 50px;
  place-items: center;
  border-radius: 15px;
  background: #edf2ed;
  color: #527a61;
  font-size: 24px;
}

.empty-menu h2 {
  margin: 15px 0 5px;
  color: #33463a;
  font-size: 18px;
}

.empty-menu p {
  max-width: 430px;
  margin: 0 0 15px;
  color: #849087;
  font-size: 13px;
  line-height: 1.6;
}

.food-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.food-card {
  overflow: hidden;
  border: 1px solid #e7ebe5;
  border-radius: 16px;
  background: #fff;
  transition:
    transform 160ms ease,
    box-shadow 160ms ease;
}

.food-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 30px rgba(37, 57, 44, 0.08);
}

.food-image-wrap {
  position: relative;
  height: 190px;
  overflow: hidden;
  background: #edf1eb;
}

.food-image-wrap img,
.food-image-placeholder {
  display: grid;
  width: 100%;
  height: 100%;
  place-items: center;
  color: #83a08c;
  font-size: 52px;
  object-fit: cover;
}

.available-badge {
  position: absolute;
  top: 12px;
  left: 12px;
  padding: 6px 9px;
  border-radius: 20px;
}

.food-details {
  padding: 16px;
}

.food-title-row {
  display: flex;
  align-items: start;
  justify-content: space-between;
  gap: 10px;
}

.food-category {
  color: #7d8b81;
  font-size: 10px;
}

.food-title-row h3 {
  margin: 4px 0 0;
  color: #2f4036;
  font-size: 16px;
  font-weight: 650;
}

.food-price {
  flex: 0 0 auto;
  color: #286347;
  font-size: 14px;
  white-space: nowrap;
}

.food-description {
  min-height: 36px;
  margin: 10px 0 14px;
  color: #758078;
  font-size: 12px;
  line-height: 1.5;
}

.cart-button {
  width: 100%;
  min-height: 40px;
  border-radius: 10px;
}

@media (max-width: 950px) {
  .food-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .menu-content {
    padding: 25px 17px 35px;
  }

  .filter-panel {
    align-items: stretch;
    flex-direction: column;
  }

  .category-select {
    width: 100%;
  }
}

@media (max-width: 520px) {
  .page-heading {
    align-items: start;
    flex-direction: column;
  }

  .food-grid {
    grid-template-columns: 1fr;
  }

  .food-image-wrap {
    height: 205px;
  }
}
</style>
