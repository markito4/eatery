import { authenticatedRequest } from './auth';

export interface Category {
  id: number;
  name: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface FoodItem {
  id: number;
  name: string;
  description: string;
  category: Pick<Category, 'id' | 'name'>;
  price: string;
  image: string | null;
  is_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface CategoryInput {
  name: string;
  description: string;
}

export interface FoodItemInput {
  name: string;
  description: string;
  category_id: number;
  price: string;
  is_available: boolean;
  image?: File;
}

export interface CartItem {
  id: number;
  food_item: FoodItem;
  quantity: number;
  line_total: string;
}

export interface ShoppingCart {
  id: number;
  items: CartItem[];
  item_count: number;
  subtotal: string;
}

export interface PlacedOrderItem {
  id: number;
  food_item_id: number | null;
  name: string;
  unit_price: string;
  quantity: number;
  line_total: string;
}

export interface PlacedOrder {
  id: number;
  status: string;
  total: string;
  created_at: string;
  items: PlacedOrderItem[];
}

export interface BuyerOrder {
  id: number;
  status: string;
  total: string;
  created_at: string;
  updated_at: string;
  items: PlacedOrderItem[];
  buyer_name: string;
  buyer_phone: string;
}

export interface VendorOrderSummary {
  new_orders: number;
  pending_orders: number;
  completed_orders: number;
  total_sales: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value);
}

function isCategory(value: unknown): value is Category {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    typeof value.name === 'string' &&
    typeof value.description === 'string' &&
    typeof value.created_at === 'string' &&
    typeof value.updated_at === 'string'
  );
}

function isFoodItem(value: unknown): value is FoodItem {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    typeof value.name === 'string' &&
    typeof value.description === 'string' &&
    isRecord(value.category) &&
    typeof value.category.id === 'number' &&
    typeof value.category.name === 'string' &&
    typeof value.price === 'string' &&
    (typeof value.image === 'string' || value.image === null) &&
    typeof value.is_available === 'boolean' &&
    typeof value.created_at === 'string' &&
    typeof value.updated_at === 'string'
  );
}

function requireCategory(value: unknown): Category {
  if (!isCategory(value)) throw new Error('The server returned an invalid category.');
  return value;
}

function requireFoodItem(value: unknown): FoodItem {
  if (!isFoodItem(value)) throw new Error('The server returned an invalid food item.');
  return value;
}

function isCartItem(value: unknown): value is CartItem {
  return (
    isRecord(value) &&
    isInteger(value.id) &&
    isFoodItem(value.food_item) &&
    isInteger(value.quantity) &&
    typeof value.line_total === 'string'
  );
}

function requireCart(value: unknown): ShoppingCart {
  if (
    !isRecord(value) ||
    !isInteger(value.id) ||
    !Array.isArray(value.items) ||
    !value.items.every(isCartItem) ||
    !isInteger(value.item_count) ||
    typeof value.subtotal !== 'string'
  ) {
    throw new Error('The server returned an invalid cart.');
  }
  return {
    id: value.id,
    items: value.items,
    item_count: value.item_count,
    subtotal: value.subtotal,
  };
}

function isPlacedOrderItem(value: unknown): value is PlacedOrderItem {
  return (
    isRecord(value) &&
    isInteger(value.id) &&
    (value.food_item_id === null || isInteger(value.food_item_id)) &&
    typeof value.name === 'string' &&
    typeof value.unit_price === 'string' &&
    isInteger(value.quantity) &&
    typeof value.line_total === 'string'
  );
}

function requirePlacedOrder(value: unknown): PlacedOrder {
  if (
    !isRecord(value) ||
    !isInteger(value.id) ||
    typeof value.status !== 'string' ||
    typeof value.total !== 'string' ||
    typeof value.created_at !== 'string' ||
    !Array.isArray(value.items) ||
    !value.items.every(isPlacedOrderItem)
  ) {
    throw new Error('The server returned an invalid order.');
  }
  return {
    id: value.id,
    status: value.status,
    total: value.total,
    created_at: value.created_at,
    items: value.items,
  };
}

function requireBuyerOrder(value: unknown): BuyerOrder {
  const order = requirePlacedOrder(value);
  if (
    !isRecord(value) ||
    typeof value.updated_at !== 'string' ||
    typeof value.buyer_name !== 'string' ||
    typeof value.buyer_phone !== 'string'
  ) {
    throw new Error('The server returned an invalid order.');
  }
  return {
    ...order,
    updated_at: value.updated_at,
    buyer_name: value.buyer_name,
    buyer_phone: value.buyer_phone,
  };
}

export async function fetchCategories(): Promise<Category[]> {
  const result = await authenticatedRequest('menu/categories/');
  if (!Array.isArray(result)) throw new Error('The server returned invalid categories.');
  return result.map(requireCategory);
}

export async function fetchFoodItems(): Promise<FoodItem[]> {
  const result = await authenticatedRequest('menu/foods/');
  if (!Array.isArray(result)) throw new Error('The server returned invalid food items.');
  return result.map(requireFoodItem);
}

export async function fetchCart(): Promise<ShoppingCart> {
  return requireCart(await authenticatedRequest('cart/'));
}

export async function addCartItem(
  foodItemId: number,
  quantity = 1,
): Promise<ShoppingCart> {
  const result = await authenticatedRequest('cart/items/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ food_item_id: foodItemId, quantity }),
  });
  return requireCart(result);
}

export async function updateCartItem(
  cartItemId: number,
  quantity: number,
): Promise<ShoppingCart> {
  const result = await authenticatedRequest(`cart/items/${cartItemId}/`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ quantity }),
  });
  return requireCart(result);
}

export async function removeCartItem(cartItemId: number): Promise<void> {
  await authenticatedRequest(`cart/items/${cartItemId}/`, { method: 'DELETE' });
}

export async function checkoutCart(): Promise<PlacedOrder> {
  const result = await authenticatedRequest('orders/checkout/', {
    method: 'POST',
  });
  return requirePlacedOrder(result);
}

export async function fetchMyOrders(): Promise<BuyerOrder[]> {
  const result = await authenticatedRequest('orders/my/');
  if (!Array.isArray(result)) {
    throw new Error('The server returned invalid orders.');
  }
  return result.map(requireBuyerOrder);
}

export async function cancelMyOrder(orderId: number): Promise<BuyerOrder> {
  const result = await authenticatedRequest(`orders/my/${orderId}/`, {
    method: 'POST',
  });
  return requireBuyerOrder(result);
}

export async function fetchVendorOrders(
  statusFilter?: string,
): Promise<BuyerOrder[]> {
  const suffix = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
  const result = await authenticatedRequest(`orders/vendor/${suffix}`);
  if (!Array.isArray(result)) {
    throw new Error('The server returned invalid orders.');
  }
  return result.map(requireBuyerOrder);
}

export async function setVendorOrderStatus(
  orderId: number,
  status: string,
): Promise<BuyerOrder> {
  const result = await authenticatedRequest(
    `orders/vendor/${orderId}/status/`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    },
  );
  return requireBuyerOrder(result);
}

export async function fetchVendorOrderSummary(): Promise<VendorOrderSummary> {
  const result = await authenticatedRequest('orders/vendor/summary/');
  if (
    !isRecord(result) ||
    !isInteger(result.new_orders) ||
    !isInteger(result.pending_orders) ||
    !isInteger(result.completed_orders) ||
    typeof result.total_sales !== 'string'
  ) {
    throw new Error('The server returned invalid order summary values.');
  }
  return {
    new_orders: result.new_orders,
    pending_orders: result.pending_orders,
    completed_orders: result.completed_orders,
    total_sales: result.total_sales,
  };
}

export async function saveCategory(
  input: CategoryInput,
  id?: number,
): Promise<Category> {
  const result = await authenticatedRequest(
    id ? `menu/categories/${id}/` : 'menu/categories/',
    {
      method: id ? 'PATCH' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    },
  );
  return requireCategory(result);
}

export async function deleteCategory(id: number): Promise<void> {
  await authenticatedRequest(`menu/categories/${id}/`, { method: 'DELETE' });
}

export async function saveFoodItem(
  input: FoodItemInput,
  id?: number,
): Promise<FoodItem> {
  const formData = new FormData();
  formData.set('name', input.name);
  formData.set('description', input.description);
  formData.set('category_id', String(input.category_id));
  formData.set('price', input.price);
  formData.set('is_available', String(input.is_available));
  if (input.image) formData.set('image', input.image);

  const result = await authenticatedRequest(
    id ? `menu/foods/${id}/` : 'menu/foods/',
    {
      method: id ? 'PATCH' : 'POST',
      body: formData,
    },
  );
  return requireFoodItem(result);
}

export async function setFoodAvailability(
  id: number,
  isAvailable: boolean,
): Promise<FoodItem> {
  const result = await authenticatedRequest(`menu/foods/${id}/`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ is_available: isAvailable }),
  });
  return requireFoodItem(result);
}

export async function deleteFoodItem(id: number): Promise<void> {
  await authenticatedRequest(`menu/foods/${id}/`, { method: 'DELETE' });
}
