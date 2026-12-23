const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api'
).replace(/\/+$/, '');

export interface AuthSession {
  access: string;
  refresh: string;
  role: 'buyer' | 'vendor';
}

export interface CurrentAccount {
  id: number;
  display_name: string;
  phone_number: string;
  role: 'buyer' | 'vendor';
  sms_order_updates_enabled: boolean;
}

export class APIError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export class SessionExpiredError extends Error {}

interface OTPRequestResult {
  detail: string;
  expires_in: number;
  resend_after: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function getErrorMessage(value: unknown): string | undefined {
  if (!isRecord(value)) return undefined;
  if (typeof value.detail === 'string') return value.detail;
  for (const messages of Object.values(value)) {
    if (typeof messages === 'string') return messages;
    if (Array.isArray(messages) && typeof messages[0] === 'string') {
      return messages[0];
    }
  }
  return undefined;
}

async function readJSON(response: Response): Promise<unknown> {
  const contentType = response.headers.get('content-type') ?? '';
  return contentType.includes('application/json') ? response.json() : null;
}

async function post(path: string, body: Record<string, string>): Promise<unknown> {
  const response = await fetch(`${API_BASE_URL}/auth/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const result = await readJSON(response);

  if (!response.ok) {
    throw new APIError(
      getErrorMessage(result) ??
        `The request could not be completed (${response.status}).`,
      response.status,
    );
  }

  return result;
}

export async function requestOTP(phoneNumber: string): Promise<OTPRequestResult> {
  const result = await post('otp/request/', { phone_number: phoneNumber });
  if (
    !isRecord(result) ||
    typeof result.detail !== 'string' ||
    typeof result.expires_in !== 'number' ||
    typeof result.resend_after !== 'number'
  ) {
    throw new Error('The server returned an invalid response.');
  }
  return {
    detail: result.detail,
    expires_in: result.expires_in,
    resend_after: result.resend_after,
  };
}

export function clearSession(): void {
  sessionStorage.removeItem('eatery_access');
  sessionStorage.removeItem('eatery_refresh');
  sessionStorage.removeItem('eatery_role');
  sessionStorage.removeItem('eatery_account_id');
}

export async function authenticatedRequest(
  path: string,
  init: RequestInit = {},
): Promise<unknown> {
  let access = sessionStorage.getItem('eatery_access');
  if (!access) {
    clearSession();
    throw new SessionExpiredError('Sign in to continue.');
  }

  const send = (token: string) => {
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${token}`);
    return fetch(`${API_BASE_URL}/${path}`, { ...init, headers });
  };
  let response = await send(access);

  if (response.status === 401) {
    const refresh = sessionStorage.getItem('eatery_refresh');
    if (!refresh) {
      clearSession();
      throw new SessionExpiredError('Your session has ended. Please sign in again.');
    }

    let refreshed: unknown;
    try {
      refreshed = await post('token/refresh/', { refresh });
    } catch (reason) {
      if (reason instanceof APIError && reason.status === 401) {
        clearSession();
        throw new SessionExpiredError('Your session has ended. Please sign in again.');
      }
      throw reason;
    }

    if (!isRecord(refreshed) || typeof refreshed.access !== 'string') {
      throw new Error('The server returned an invalid refresh response.');
    }
    access = refreshed.access;
    sessionStorage.setItem('eatery_access', access);
    response = await send(access);
  }

  const result = await readJSON(response);
  if (response.status === 401) {
    clearSession();
    throw new SessionExpiredError('Your session has ended. Please sign in again.');
  }
  if (!response.ok) {
    throw new APIError(
      getErrorMessage(result) ??
        `The request could not be completed (${response.status}).`,
      response.status,
    );
  }
  return result;
}

export async function fetchCurrentAccount(): Promise<CurrentAccount> {
  const result = await authenticatedRequest('auth/me/');
  if (
    !isRecord(result) ||
    typeof result.id !== 'number' ||
    typeof result.display_name !== 'string' ||
    typeof result.phone_number !== 'string' ||
    (result.role !== 'buyer' && result.role !== 'vendor') ||
    typeof result.sms_order_updates_enabled !== 'boolean'
  ) {
    throw new Error('The server returned invalid account details.');
  }
  sessionStorage.setItem('eatery_account_id', String(result.id));
  return {
    id: result.id,
    display_name: result.display_name,
    phone_number: result.phone_number,
    role: result.role,
    sms_order_updates_enabled: result.sms_order_updates_enabled,
  };
}

export async function updateSMSOrderPreference(enabled: boolean): Promise<boolean> {
  const result = await authenticatedRequest('auth/me/', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sms_order_updates_enabled: enabled }),
  });
  if (!isRecord(result) || typeof result.sms_order_updates_enabled !== 'boolean') {
    throw new Error('The server returned an invalid SMS preference response.');
  }
  return result.sms_order_updates_enabled;
}

export async function verifyOTP(
  phoneNumber: string,
  code: string,
): Promise<AuthSession> {
  const result = await post('otp/verify/', {
    phone_number: phoneNumber,
    code,
  });
  if (
    !isRecord(result) ||
    typeof result.access !== 'string' ||
    typeof result.refresh !== 'string' ||
    (result.role !== 'buyer' && result.role !== 'vendor')
  ) {
    throw new Error('The server returned an invalid response.');
  }
  return {
    access: result.access,
    refresh: result.refresh,
    role: result.role,
  };
}
