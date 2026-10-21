const baseUrl = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(
  /\/$/,
  '',
);

export const apiDocsUrl = `${baseUrl.replace(/\/api\/v1$/, '')}/docs`;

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
    headers: { Accept: 'application/json' },
    signal: signal
      ? AbortSignal.any([signal, AbortSignal.timeout(5000)])
      : AbortSignal.timeout(5000),
  });
  if (!response.ok) {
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
  const response = await fetch(`${baseUrl}/${path.replace(/^\//, '')}`, {
    method,
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(10_000),
  });
  if (!response.ok) {
    throw await responseError(response);
  }
  return response.json() as Promise<TResponse>;
}
