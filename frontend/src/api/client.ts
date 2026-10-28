const baseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(
  /\/$/,
  '',
);

export const apiDocsUrl = `${baseUrl.replace(/\/api\/v1$/, '')}/docs`;

// Memory only. Never store passwords, session credentials, or CSRF tokens in web storage.
let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;
let authGeneration = 0;
export function resetCsrfToken() {
  authGeneration += 1;
  csrfToken = null;
  csrfRequest = null;
}
export function setCsrfToken(token: string) {
  csrfToken = token;
}
export async function getCsrfToken(): Promise<string> {
  if (csrfToken) return csrfToken;
  if (!csrfRequest) {
    const generation = authGeneration;
    csrfRequest = apiGet<{ csrf_token: string }>('auth/csrf')
      .then((result) => {
        if (generation !== authGeneration) throw new Error('Session changed. Please try again.');
        csrfToken = result.csrf_token;
        return result.csrf_token;
      })
      .finally(() => {
        if (generation === authGeneration) csrfRequest = null;
      });
  }
  return csrfRequest;
}

function checkSession(response: Response, path: string) {
  if (response.status === 401 && !path.startsWith('auth/') && !path.startsWith('health')) {
    resetCsrfToken();
    window.dispatchEvent(new Event('opsiq:session-expired'));
  }
  if (response.status === 403) resetCsrfToken();
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function responseError(response: Response): Promise<ApiError> {
  // Only render the server's intentional error envelope, never arbitrary response bodies.
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'error' in body) {
      const error = body.error;
      if (
        error &&
        typeof error === 'object' &&
        'message' in error &&
        'code' in error &&
        typeof error.message === 'string' &&
        typeof error.code === 'string'
      ) {
        return new ApiError(error.message, response.status, error.code);
      }
    }
  } catch {
    // Proxies can return non-JSON error pages; use the safe fallback below.
  }
  return new ApiError(`Request failed (${response.status}). Please try again.`, response.status);
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${baseUrl}/${path.replace(/^\//, '')}`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
    signal: signal
      ? AbortSignal.any([signal, AbortSignal.timeout(5000)])
      : AbortSignal.timeout(5000),
  });
  if (!response.ok) {
    checkSession(response, path);
    throw await responseError(response);
  }
  return response.json() as Promise<T>;
}

export async function apiPost<TResponse, TBody>(path: string, body: TBody): Promise<TResponse> {
  return apiWrite<TResponse, TBody>('POST', path, body);
}

export async function apiPatch<TResponse, TBody>(path: string, body: TBody): Promise<TResponse> {
  return apiWrite<TResponse, TBody>('PATCH', path, body);
}

async function apiWrite<TResponse, TBody>(
  method: 'POST' | 'PATCH',
  path: string,
  body: TBody,
): Promise<TResponse> {
  const generation = authGeneration;
  const token = await getCsrfToken();
  const response = await fetch(`${baseUrl}/${path.replace(/^\//, '')}`, {
    method,
    credentials: 'include',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-CSRF-Token': token,
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(10_000),
  });
  if (!path.startsWith('auth/') && generation !== authGeneration) {
    throw new Error('Session changed. Reload before retrying.');
  }
  if (!response.ok) {
    checkSession(response, path);
    throw await responseError(response);
  }
  if (response.status === 204) return undefined as TResponse;
  return response.json() as Promise<TResponse>;
}
