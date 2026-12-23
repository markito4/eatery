import { authenticatedRequest } from './auth';

export interface ChatMessage {
  id: number;
  sender_id: number;
  body: string;
  created_at: string;
  read_at: string | null;
}

export interface Conversation {
  id: number;
  buyer: number;
  vendor: number;
  buyer_name: string;
  vendor_name: string;
  unread_count: number;
  last_message: ChatMessage | null;
  created_at: string;
  updated_at: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function requireMessage(value: unknown): ChatMessage {
  if (
    !isRecord(value) ||
    typeof value.id !== 'number' ||
    typeof value.sender_id !== 'number' ||
    typeof value.body !== 'string' ||
    typeof value.created_at !== 'string' ||
    (value.read_at !== null && typeof value.read_at !== 'string')
  ) {
    throw new Error('The server returned an invalid message.');
  }
  return {
    id: value.id,
    sender_id: value.sender_id,
    body: value.body,
    created_at: value.created_at,
    read_at: value.read_at,
  };
}

function requireConversation(value: unknown): Conversation {
  if (
    !isRecord(value) ||
    typeof value.id !== 'number' ||
    typeof value.buyer !== 'number' ||
    typeof value.vendor !== 'number' ||
    typeof value.buyer_name !== 'string' ||
    typeof value.vendor_name !== 'string' ||
    typeof value.unread_count !== 'number' ||
    typeof value.created_at !== 'string' ||
    typeof value.updated_at !== 'string'
  ) {
    throw new Error('The server returned an invalid conversation.');
  }
  return {
    id: value.id,
    buyer: value.buyer,
    vendor: value.vendor,
    buyer_name: value.buyer_name,
    vendor_name: value.vendor_name,
    unread_count: value.unread_count,
    last_message:
      value.last_message === null
        ? null
        : requireMessage(value.last_message),
    created_at: value.created_at,
    updated_at: value.updated_at,
  };
}

export async function fetchConversations(): Promise<Conversation[]> {
  const result = await authenticatedRequest('conversations/');
  if (!Array.isArray(result)) {
    throw new Error('The server returned invalid conversations.');
  }
  return result.map(requireConversation);
}

export async function ensureBuyerConversation(): Promise<Conversation> {
  return requireConversation(
    await authenticatedRequest('conversations/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
  );
}

export async function ensureVendorConversation(
  buyerId: number,
): Promise<Conversation> {
  return requireConversation(
    await authenticatedRequest('conversations/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ buyer_id: buyerId }),
    }),
  );
}

export async function fetchMessages(
  conversationId: number,
): Promise<ChatMessage[]> {
  const result = await authenticatedRequest(
    `conversations/${conversationId}/messages/`,
  );
  if (!Array.isArray(result)) {
    throw new Error('The server returned invalid messages.');
  }
  return result.map(requireMessage);
}

export async function sendMessage(
  conversationId: number,
  body: string,
): Promise<ChatMessage> {
  return requireMessage(
    await authenticatedRequest(
      `conversations/${conversationId}/messages/`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ body }),
      },
    ),
  );
}

export async function markConversationRead(
  conversationId: number,
): Promise<void> {
  await authenticatedRequest(
    `conversations/${conversationId}/read/`,
    { method: 'POST' },
  );
}
