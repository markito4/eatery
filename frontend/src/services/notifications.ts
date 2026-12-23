import { authenticatedRequest } from './auth';

export interface AppNotification {
  id: number;
  notification_type: string;
  title: string;
  body: string;
  link: string;
  created_at: string;
  read_at: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function requireNotification(value: unknown): AppNotification {
  if (
    !isRecord(value) ||
    typeof value.id !== 'number' ||
    typeof value.notification_type !== 'string' ||
    typeof value.title !== 'string' ||
    typeof value.body !== 'string' ||
    typeof value.link !== 'string' ||
    typeof value.created_at !== 'string' ||
    (value.read_at !== null && typeof value.read_at !== 'string')
  ) {
    throw new Error('The server returned an invalid notification.');
  }
  return {
    id: value.id,
    notification_type: value.notification_type,
    title: value.title,
    body: value.body,
    link: value.link,
    created_at: value.created_at,
    read_at: value.read_at,
  };
}

export async function fetchNotifications(): Promise<AppNotification[]> {
  const result = await authenticatedRequest('notifications/');
  if (!Array.isArray(result)) {
    throw new Error('The server returned invalid notifications.');
  }
  return result.map(requireNotification);
}

export async function fetchUnreadNotificationCount(): Promise<number> {
  const result = await authenticatedRequest('notifications/unread-count/');
  if (
    !isRecord(result) ||
    typeof result.unread_count !== 'number'
  ) {
    throw new Error('The server returned an invalid unread count.');
  }
  return result.unread_count;
}

export async function markNotificationRead(id: number): Promise<void> {
  await authenticatedRequest(`notifications/${id}/read/`, {
    method: 'POST',
  });
}

export async function markAllNotificationsRead(): Promise<void> {
  await authenticatedRequest('notifications/read-all/', {
    method: 'POST',
  });
}
