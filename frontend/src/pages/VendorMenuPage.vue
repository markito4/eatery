<template>
  <q-page class="menu-page">
    <div v-if="loading" class="page-state">
      <q-spinner-dots size="42px" color="primary" />
      <p>Loading your menu...</p>
    </div>

    <div v-else class="menu-content">
      <div class="page-heading">
        <div>
          <p class="eyebrow">VENDOR DASHBOARD</p>
          <h1>Manage menu</h1>
          <p class="page-subtitle">Keep food items and categories up to date.</p>
        </div>
        <div class="heading-actions">
          <q-btn
            outline
            color="primary"
            icon="category"
            label="Categories"
            no-caps
            @click="openCategoryForm()"
          />
          <q-btn
            color="primary"
            icon="add"
            label="Add food"
            no-caps
            :disable="categories.length === 0"
            @click="openFoodForm()"
          />
        </div>
      </div>

      <q-banner v-if="errorMessage" class="feedback-banner feedback-error" rounded role="alert">
        {{ errorMessage }}
        <template #action>
          <q-btn flat label="Dismiss" no-caps @click="errorMessage = ''" />
        </template>
      </q-banner>
      <q-banner
        v-if="successMessage"
        class="feedback-banner feedback-success"
        rounded
        role="status"
      >
        {{ successMessage }}
        <template #action>
          <q-btn flat label="Dismiss" no-caps @click="successMessage = ''" />
        </template>
      </q-banner>

      <div class="summary-grid">
        <article class="summary-card">
          <div class="summary-icon icon-food"><q-icon name="restaurant_menu" /></div>
          <span>Total food items</span>
          <strong>{{ foodItems.length }}</strong>
        </article>
        <article class="summary-card">
          <div class="summary-icon icon-available"><q-icon name="check_circle" /></div>
          <span>Available now</span>
          <strong>{{ availableCount }}</strong>
        </article>
        <article class="summary-card">
          <div class="summary-icon icon-categories"><q-icon name="category" /></div>
          <span>Categories</span>
          <strong>{{ categories.length }}</strong>
        </article>
      </div>

      <div v-if="categories.length === 0" class="empty-menu">
        <div class="empty-icon"><q-icon name="restaurant_menu" /></div>
        <h2>Start with a food category</h2>
        <p>Create a category first, then add food items to your menu.</p>
        <q-btn
          color="primary"
          icon="add"
          label="Add category"
          no-caps
          @click="openCategoryForm()"
        />
      </div>

      <template v-else>
        <div class="menu-toolbar">
          <div>
            <h2>Your food items</h2>
            <p>{{ foodItems.length }} {{ foodItems.length === 1 ? 'item' : 'items' }}</p>
          </div>
          <q-select
            v-model="categoryFilter"
            class="category-filter"
            dense
            outlined
            emit-value
            map-options
            option-label="name"
            option-value="id"
            :options="categoryFilterOptions"
            label="Filter category"
            aria-label="Filter menu by category"
          />
        </div>

        <div v-if="visibleFoodItems.length" class="food-grid">
          <article v-for="food in visibleFoodItems" :key="food.id" class="food-card">
            <div class="food-image-wrap">
              <img v-if="food.image" :src="food.image" :alt="food.name" class="food-image" />
              <div v-else class="food-image-placeholder" aria-hidden="true">
                <q-icon name="restaurant" />
              </div>
              <q-badge
                v-if="!food.is_available"
                class="availability-badge"
                color="grey-7"
                label="Unavailable"
              />
            </div>
            <div class="food-details">
              <div class="food-title-row">
                <div class="food-title-copy">
                  <h3>{{ food.name }}</h3>
                  <span>{{ food.category.name }}</span>
                </div>
                <strong class="food-price">GHS {{ Number(food.price).toFixed(2) }}</strong>
              </div>
              <p class="food-description">
                {{ food.description || 'No description added.' }}
              </p>
              <div class="food-actions">
                <q-toggle
                  :model-value="food.is_available"
                  :disable="busyAvailabilityIds.has(food.id)"
                  :label="food.is_available ? 'Available' : 'Unavailable'"
                  color="primary"
                  @update:model-value="setAvailability(food, $event)"
                />
                <div class="food-action-buttons">
                  <q-btn
                    flat
                    round
                    dense
                    icon="edit"
                    aria-label="Edit food item"
                    @click="openFoodForm(food)"
                  />
                  <q-btn
                    flat
                    round
                    dense
                    color="negative"
                    icon="delete_outline"
                    aria-label="Delete food item"
                    @click="foodToDelete = food"
                  />
                </div>
              </div>
            </div>
          </article>
        </div>

        <div v-else class="empty-filter">
          <q-icon name="search_off" size="30px" />
          <p>No food items in this category yet.</p>
        </div>
      </template>

      <section class="category-section">
        <div class="menu-toolbar">
          <div>
            <h2>Food categories</h2>
            <p>Organize your menu for buyers.</p>
          </div>
          <q-btn
            flat
            color="primary"
            icon="add"
            label="Add category"
            no-caps
            @click="openCategoryForm()"
          />
        </div>
        <div v-if="categories.length" class="category-list">
          <article v-for="category in categories" :key="category.id" class="category-row">
            <div class="category-copy">
              <div class="category-icon"><q-icon name="category" /></div>
              <div>
                <strong>{{ category.name }}</strong>
                <span>{{ category.description || 'No description' }}</span>
              </div>
            </div>
            <div class="category-actions">
              <q-badge color="grey-2" text-color="grey-8">
                {{ foodCountByCategory[category.id] ?? 0 }}
                {{ (foodCountByCategory[category.id] ?? 0) === 1 ? 'item' : 'items' }}
              </q-badge>
              <q-btn
                flat
                round
                dense
                icon="edit"
                aria-label="Edit category"
                @click="openCategoryForm(category)"
              />
              <q-btn
                flat
                round
                dense
                color="negative"
                icon="delete_outline"
                aria-label="Delete category"
                :disable="(foodCountByCategory[category.id] ?? 0) > 0"
                :title="
                  (foodCountByCategory[category.id] ?? 0) > 0
                    ? 'Remove or reassign this category food first'
                    : 'Delete category'
                "
                @click="categoryToDelete = category"
              />
            </div>
          </article>
        </div>
        <div v-else class="category-empty">Categories will appear here after you add them.</div>
      </section>
    </div>

    <q-dialog v-model="foodDialog" persistent>
      <q-card class="form-dialog">
        <q-form @submit.prevent="submitFood">
          <q-card-section>
            <div class="dialog-heading">
              <div>
                <p class="eyebrow">{{ foodForm.id ? 'UPDATE MENU' : 'NEW MENU ITEM' }}</p>
                <h2>{{ foodForm.id ? 'Edit food item' : 'Add food item' }}</h2>
              </div>
              <q-btn v-close-popup flat round dense icon="close" aria-label="Close dialog" />
            </div>
          </q-card-section>
          <q-card-section class="q-pt-none form-fields">
            <q-input
              v-model.trim="foodForm.name"
              outlined
              label="Food name"
              maxlength="120"
              :rules="[(value) => !!value || 'Enter a food name']"
            />
            <q-input
              v-model.trim="foodForm.description"
              outlined
              type="textarea"
              label="Description"
              maxlength="2000"
              autogrow
            />
            <div class="form-row">
              <q-select
                v-model="foodForm.categoryId"
                outlined
                emit-value
                map-options
                option-label="name"
                option-value="id"
                :options="categories"
                label="Category"
                :rules="[(value) => value !== null || 'Choose a category']"
              />
              <q-input
                v-model="foodForm.price"
                outlined
                type="number"
                min="0.01"
                step="0.01"
                label="Price (GHS)"
                :rules="[(value) => Number(value) > 0 || 'Enter a price above zero']"
              />
            </div>
            <div class="image-field">
              <label for="food-image">Food image</label>
              <input
                id="food-image"
                type="file"
                accept="image/*"
                :required="foodForm.id === null && selectedImage === null"
                @change="selectImage"
              />
              <span>Image files up to 5 MB.</span>
              <img
                v-if="!selectedImage && foodForm.currentImage"
                :src="foodForm.currentImage"
                :alt="`${foodForm.name} current image`"
                class="current-image"
              />
            </div>
            <q-toggle
              v-model="foodForm.isAvailable"
              color="primary"
              label="Available to buyers"
            />
          </q-card-section>
          <q-card-actions align="right" class="dialog-actions">
            <q-btn flat label="Cancel" no-caps v-close-popup />
            <q-btn
              color="primary"
              :label="foodForm.id ? 'Save changes' : 'Add food'"
              type="submit"
              :loading="saving"
              no-caps
            />
          </q-card-actions>
        </q-form>
      </q-card>
    </q-dialog>

    <q-dialog v-model="categoryDialog" persistent>
      <q-card class="form-dialog">
        <q-form @submit.prevent="submitCategory">
          <q-card-section>
            <div class="dialog-heading">
              <div>
                <p class="eyebrow">MENU ORGANIZATION</p>
                <h2>{{ categoryForm.id ? 'Edit category' : 'Add category' }}</h2>
              </div>
              <q-btn v-close-popup flat round dense icon="close" aria-label="Close dialog" />
            </div>
          </q-card-section>
          <q-card-section class="q-pt-none form-fields">
            <q-input
              v-model.trim="categoryForm.name"
              outlined
              label="Category name"
              maxlength="80"
              :rules="[(value) => !!value || 'Enter a category name']"
            />
            <q-input
              v-model.trim="categoryForm.description"
              outlined
              type="textarea"
              label="Description (optional)"
              maxlength="240"
              autogrow
            />
          </q-card-section>
          <q-card-actions align="right" class="dialog-actions">
            <q-btn flat label="Cancel" no-caps v-close-popup />
            <q-btn
              color="primary"
              :label="categoryForm.id ? 'Save changes' : 'Add category'"
              type="submit"
              :loading="saving"
              no-caps
            />
          </q-card-actions>
        </q-form>
      </q-card>
    </q-dialog>

    <q-dialog :model-value="foodToDelete !== null" @update:model-value="foodToDelete = null">
      <q-card class="confirm-dialog">
        <q-card-section>
          <h2>Delete food item?</h2>
          <p>{{ foodToDelete?.name }} will be removed from the menu. This cannot be undone.</p>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat label="Keep item" no-caps @click="foodToDelete = null" />
          <q-btn
            color="negative"
            label="Delete item"
            no-caps
            :loading="saving"
            @click="confirmDeleteFood"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <q-dialog
      :model-value="categoryToDelete !== null"
      @update:model-value="categoryToDelete = null"
    >
      <q-card class="confirm-dialog">
        <q-card-section>
          <h2>Delete category?</h2>
          <p>{{ categoryToDelete?.name }} will be removed from your menu.</p>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn flat label="Keep category" no-caps @click="categoryToDelete = null" />
          <q-btn
            color="negative"
            label="Delete category"
            no-caps
            :loading="saving"
            @click="confirmDeleteCategory"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </q-page>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { clearSession, SessionExpiredError } from '@/services/auth';
import {
  deleteCategory,
  deleteFoodItem,
  fetchCategories,
  fetchFoodItems,
  saveCategory,
  saveFoodItem,
  setFoodAvailability,
  type Category,
  type FoodItem,
} from '@/services/menu';

const router = useRouter();
const categories = ref<Category[]>([]);
const foodItems = ref<FoodItem[]>([]);
const loading = ref(true);
const saving = ref(false);
const errorMessage = ref('');
const successMessage = ref('');
const categoryDialog = ref(false);
const foodDialog = ref(false);
const categoryToDelete = ref<Category | null>(null);
const foodToDelete = ref<FoodItem | null>(null);
const categoryFilter = ref(0);
const selectedImage = ref<File | null>(null);
const busyAvailabilityIds = ref(new Set<number>());
const categoryForm = reactive({ id: null as number | null, name: '', description: '' });
const foodForm = reactive({
  id: null as number | null,
  name: '',
  description: '',
  categoryId: null as number | null,
  price: '',
  isAvailable: true,
  currentImage: null as string | null,
});

const availableCount = computed(() => foodItems.value.filter((item) => item.is_available).length);
const foodCountByCategory = computed(() => {
  const counts: Record<number, number> = {};
  for (const item of foodItems.value) {
    counts[item.category.id] = (counts[item.category.id] ?? 0) + 1;
  }
  return counts;
});
const categoryFilterOptions = computed(() => [
  { id: 0, name: 'All categories' },
  ...categories.value.map(({ id, name }) => ({ id, name })),
]);
const visibleFoodItems = computed(() =>
  categoryFilter.value
    ? foodItems.value.filter((item) => item.category.id === categoryFilter.value)
    : foodItems.value,
);

function showError(reason: unknown, fallback: string) {
  if (reason instanceof SessionExpiredError) {
    clearSession();
    void router.replace({ name: 'login' });
    return;
  }
  errorMessage.value = reason instanceof Error ? reason.message : fallback;
}

async function loadMenu() {
  loading.value = true;
  errorMessage.value = '';
  try {
    const [categoryList, foodList] = await Promise.all([fetchCategories(), fetchFoodItems()]);
    categories.value = categoryList;
    foodItems.value = foodList;
  } catch (reason) {
    showError(reason, 'The menu could not be loaded.');
  } finally {
    loading.value = false;
  }
}

function openCategoryForm(category?: Category) {
  categoryForm.id = category?.id ?? null;
  categoryForm.name = category?.name ?? '';
  categoryForm.description = category?.description ?? '';
  errorMessage.value = '';
  categoryDialog.value = true;
}

async function submitCategory() {
  saving.value = true;
  errorMessage.value = '';
  try {
    const saved = await saveCategory(
      { name: categoryForm.name, description: categoryForm.description },
      categoryForm.id ?? undefined,
    );
    if (categoryForm.id) {
      categories.value = categories.value.map((category) =>
        category.id === saved.id ? saved : category,
      );
    } else {
      categories.value = [...categories.value, saved].sort((a, b) => a.name.localeCompare(b.name));
    }
    categoryDialog.value = false;
    successMessage.value = categoryForm.id ? 'Category updated.' : 'Category added.';
  } catch (reason) {
    showError(reason, 'The category could not be saved.');
  } finally {
    saving.value = false;
  }
}

function openFoodForm(food?: FoodItem) {
  foodForm.id = food?.id ?? null;
  foodForm.name = food?.name ?? '';
  foodForm.description = food?.description ?? '';
  foodForm.categoryId = food?.category.id ?? categories.value[0]?.id ?? null;
  foodForm.price = food?.price ?? '';
  foodForm.isAvailable = food?.is_available ?? true;
  foodForm.currentImage = food?.image ?? null;
  selectedImage.value = null;
  errorMessage.value = '';
  foodDialog.value = true;
}

function selectImage(event: Event) {
  const input = event.target;
  if (input instanceof HTMLInputElement) {
    selectedImage.value = input.files?.[0] ?? null;
  }
}

async function submitFood() {
  if (foodForm.categoryId === null) {
    errorMessage.value = 'Choose a category before saving this item.';
    return;
  }

  saving.value = true;
  errorMessage.value = '';
  try {
    const saved = await saveFoodItem(
      {
        name: foodForm.name,
        description: foodForm.description,
        category_id: foodForm.categoryId,
        price: foodForm.price,
        is_available: foodForm.isAvailable,
        ...(selectedImage.value ? { image: selectedImage.value } : {}),
      },
      foodForm.id ?? undefined,
    );
    if (foodForm.id) {
      foodItems.value = foodItems.value.map((food) => (food.id === saved.id ? saved : food));
    } else {
      foodItems.value = [saved, ...foodItems.value];
    }
    foodDialog.value = false;
    successMessage.value = foodForm.id ? 'Food item updated.' : 'Food item added.';
  } catch (reason) {
    showError(reason, 'The food item could not be saved.');
  } finally {
    saving.value = false;
  }
}

async function setAvailability(food: FoodItem, isAvailable: boolean) {
  busyAvailabilityIds.value = new Set(busyAvailabilityIds.value).add(food.id);
  errorMessage.value = '';
  try {
    const updated = await setFoodAvailability(food.id, isAvailable);
    foodItems.value = foodItems.value.map((item) => (item.id === updated.id ? updated : item));
  } catch (reason) {
    showError(reason, 'Food availability could not be updated.');
  } finally {
    const pending = new Set(busyAvailabilityIds.value);
    pending.delete(food.id);
    busyAvailabilityIds.value = pending;
  }
}

async function confirmDeleteFood() {
  if (!foodToDelete.value) return;
  saving.value = true;
  errorMessage.value = '';
  try {
    await deleteFoodItem(foodToDelete.value.id);
    foodItems.value = foodItems.value.filter((food) => food.id !== foodToDelete.value?.id);
    foodToDelete.value = null;
    successMessage.value = 'Food item deleted.';
  } catch (reason) {
    showError(reason, 'The food item could not be deleted.');
  } finally {
    saving.value = false;
  }
}

async function confirmDeleteCategory() {
  if (!categoryToDelete.value) return;
  saving.value = true;
  errorMessage.value = '';
  try {
    await deleteCategory(categoryToDelete.value.id);
    categories.value = categories.value.filter(
      (category) => category.id !== categoryToDelete.value?.id,
    );
    categoryToDelete.value = null;
    successMessage.value = 'Category deleted.';
  } catch (reason) {
    showError(reason, 'The category could not be deleted.');
  } finally {
    saving.value = false;
  }
}

onMounted(loadMenu);
</script>

<style scoped>
.menu-page {
  min-height: calc(100vh - 68px);
  background: #f5f6f2;
}

.menu-content {
  width: min(100%, 1160px);
  margin: 0 auto;
  padding: 34px 34px 50px;
}

.page-state {
  display: flex;
  min-height: calc(100vh - 68px);
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: #718078;
}

.page-state p {
  margin: 0;
}

.page-heading,
.menu-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.page-heading {
  margin-bottom: 22px;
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
.menu-toolbar p {
  margin: 7px 0 0;
  color: #78847c;
  font-size: 13px;
}

.heading-actions {
  display: flex;
  gap: 10px;
}

.feedback-banner {
  margin-bottom: 12px;
  font-size: 13px;
}

.feedback-error {
  background: #fff0ed;
  color: #9c3024;
}

.feedback-success {
  background: #edf5ef;
  color: #315d43;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 13px;
  margin-bottom: 27px;
}

.summary-card {
  display: grid;
  min-height: 100px;
  grid-template-columns: 43px 1fr;
  grid-template-rows: 1fr 1fr;
  align-items: center;
  column-gap: 12px;
  padding: 15px 17px;
  border: 1px solid #e7ebe5;
  border-radius: 14px;
  background: #fff;
}

.summary-icon {
  display: grid;
  width: 42px;
  height: 42px;
  grid-row: span 2;
  place-items: center;
  border-radius: 13px;
  font-size: 20px;
}

.icon-food {
  background: #eaf2eb;
  color: #327353;
}

.icon-available {
  background: #e9f4ed;
  color: #438360;
}

.icon-categories {
  background: #fff1dd;
  color: #a77639;
}

.summary-card span {
  color: #77847c;
  font-size: 12px;
}

.summary-card strong {
  color: #2e4035;
  font-size: 20px;
  line-height: 1;
}

.menu-toolbar {
  margin: 10px 0 15px;
}

.menu-toolbar h2 {
  margin: 0;
  color: #2c3d33;
  font-size: 19px;
  font-weight: 650;
}

.category-filter {
  width: min(250px, 45%);
}

.food-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 15px;
}

.food-card {
  overflow: hidden;
  border: 1px solid #e7ebe5;
  border-radius: 15px;
  background: #fff;
}

.food-image-wrap {
  position: relative;
  height: 175px;
  overflow: hidden;
  background: #edf1eb;
}

.food-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.food-image-placeholder {
  display: grid;
  width: 100%;
  height: 100%;
  place-items: center;
  color: #83a08c;
  font-size: 52px;
}

.availability-badge {
  position: absolute;
  top: 12px;
  left: 12px;
  padding: 6px 9px;
  border-radius: 20px;
}

.food-details {
  padding: 16px 17px 12px;
}

.food-title-row,
.food-actions,
.food-action-buttons,
.category-copy,
.category-actions {
  display: flex;
  align-items: center;
}

.food-title-row,
.food-actions {
  justify-content: space-between;
  gap: 12px;
}

.food-title-copy {
  min-width: 0;
}

.food-title-copy h3 {
  overflow: hidden;
  margin: 0;
  color: #2f4036;
  font-size: 16px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.food-title-copy span {
  display: block;
  margin-top: 4px;
  color: #87918a;
  font-size: 11px;
}

.food-price {
  flex: 0 0 auto;
  color: #286347;
  font-size: 14px;
}

.food-description {
  min-height: 34px;
  margin: 11px 0 14px;
  color: #758078;
  font-size: 12px;
  line-height: 1.5;
}

.food-actions {
  padding-top: 9px;
  border-top: 1px solid #eff1ed;
}

.food-action-buttons {
  gap: 2px;
}

.empty-menu,
.empty-filter {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 35px 20px;
  border: 1px dashed #dce2da;
  border-radius: 15px;
  background: #fff;
  text-align: center;
}

.empty-menu {
  min-height: 290px;
  margin-bottom: 28px;
}

.empty-icon,
.category-icon {
  display: grid;
  width: 48px;
  height: 48px;
  place-items: center;
  border-radius: 14px;
  background: #edf2ed;
  color: #527a61;
  font-size: 23px;
}

.empty-menu h2 {
  margin: 14px 0 4px;
  color: #33463a;
  font-size: 18px;
}

.empty-menu p,
.empty-filter p {
  margin: 0 0 15px;
  color: #849087;
  font-size: 13px;
}

.empty-filter {
  min-height: 150px;
  color: #839087;
}

.category-section {
  margin-top: 33px;
}

.category-list {
  overflow: hidden;
  border: 1px solid #e7ebe5;
  border-radius: 14px;
  background: #fff;
}

.category-row,
.category-copy,
.category-actions {
  display: flex;
  align-items: center;
}

.category-row {
  justify-content: space-between;
  gap: 15px;
  padding: 12px 16px;
}

.category-row + .category-row {
  border-top: 1px solid #eff1ed;
}

.category-copy {
  min-width: 0;
  gap: 12px;
}

.category-icon {
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  border-radius: 11px;
  font-size: 18px;
}

.category-copy > div:last-child {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.category-copy strong {
  color: #34443b;
  font-size: 13px;
}

.category-copy span {
  overflow: hidden;
  color: #87918a;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.category-actions {
  flex: 0 0 auto;
  gap: 4px;
}

.category-empty {
  padding: 22px;
  border: 1px dashed #dce2da;
  border-radius: 14px;
  background: #fff;
  color: #87918a;
  font-size: 13px;
  text-align: center;
}

.form-dialog,
.confirm-dialog {
  width: min(100%, 560px);
  border-radius: 18px;
}

.confirm-dialog {
  max-width: 420px;
}

.dialog-heading {
  display: flex;
  align-items: start;
  justify-content: space-between;
}

.dialog-heading h2,
.confirm-dialog h2 {
  margin: 0;
  color: #2d4035;
  font-size: 20px;
  font-weight: 650;
}

.dialog-heading .eyebrow {
  margin-bottom: 5px;
}

.form-fields {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.image-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: #34443b;
  font-size: 13px;
}

.image-field input {
  width: 100%;
  padding: 11px;
  border: 1px dashed #cfd8d0;
  border-radius: 10px;
  background: #fafbf9;
  color: #59665e;
}

.image-field span {
  color: #89938c;
  font-size: 11px;
}

.current-image {
  width: 88px;
  height: 68px;
  border-radius: 8px;
  object-fit: cover;
}

.dialog-actions {
  padding: 12px 24px 20px;
}

.confirm-dialog p {
  margin: 10px 0 0;
  color: #748078;
  font-size: 13px;
  line-height: 1.5;
}

@media (max-width: 800px) {
  .menu-content {
    padding: 27px 19px 36px;
  }

  .food-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 600px) {
  .page-heading {
    align-items: start;
    flex-direction: column;
  }

  .heading-actions {
    width: 100%;
  }

  .heading-actions .q-btn {
    flex: 1;
  }

  .summary-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .summary-card {
    min-height: 78px;
  }

  .menu-toolbar {
    align-items: start;
    flex-direction: column;
  }

  .category-filter {
    width: 100%;
  }

  .form-row {
    grid-template-columns: 1fr;
  }
}
</style>
