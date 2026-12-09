import { env } from '../config/env';
import type { ApiErrorEnvelope } from '../types/analysis';

/**
 * Typed error representing a standardized backend API error or network/HTTP failure.
 * Never logs confidential payloads (e.g. transcripts).
 */
export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: unknown[];
  public readonly requestId?: string;
  public readonly isRetryable: boolean;

  constructor(options: {
    status: number;
    code: string;
    message: string;
    details?: unknown[];
    requestId?: string;
  }) {
    super(options.message);
    this.name = 'ApiClientError';
    this.status = options.status;
    this.code = options.code;
    this.details = options.details ?? [];
    this.requestId = options.requestId;
    this.isRetryable =
      options.status === 429 ||
      options.status === 502 ||
      options.status === 503 ||
      options.status === 504 ||
      options.status === 0;
  }
}

/**
 * Error thrown when a PRD feature depends on a backend route that is not yet implemented.
 */
export class BackendEndpointUnavailableError extends ApiClientError {
  constructor(featureName: string, expectedEndpoint: string) {
    super({
      status: 501,
      code: 'BACKEND_ENDPOINT_UNAVAILABLE',
      message: `${featureName} is unavailable because the backend endpoint (${expectedEndpoint}) is not implemented yet.`,
    });
    this.name = 'BackendEndpointUnavailableError';
  }
}

function isErrorEnvelope(data: unknown): data is ApiErrorEnvelope {
  return (
    typeof data === 'object' &&
    data !== null &&
    'error' in data &&
    typeof (data as ApiErrorEnvelope).error === 'object' &&
    (data as ApiErrorEnvelope).error !== null &&
    'message' in (data as ApiErrorEnvelope).error
  );
}

function formatFriendlyHttpMessage(status: number, fallbackMessage: string): string {
  switch (status) {
    case 400:
      return fallbackMessage || 'The request was rejected due to invalid parameters.';
    case 401:
      return fallbackMessage || 'Authentication is required or has expired. Please reconnect in Settings.';
    case 403:
      return fallbackMessage || 'You do not have permission to perform this action.';
    case 404:
      return fallbackMessage || 'The requested resource was not found.';
    case 409:
      return fallbackMessage || 'This action conflicts with the current state. Please refresh and try again.';
    case 422:
      return fallbackMessage || 'Validation failed. Please check your input fields.';
    case 429:
      return fallbackMessage || 'Rate limit reached. Please wait a moment and try again.';
    case 502:
    case 503:
    case 504:
      return fallbackMessage || 'An upstream dependency (Jira, AI model, or integration) is temporarily unavailable or timed out.';
    default:
      return fallbackMessage || `Request failed with status ${status}.`;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, timeoutMs = 30000 } = options;
  const url = `${env.apiBaseUrl}${path.startsWith('/') ? path : `/${path}`}`;

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(new DOMException('Request timeout', 'TimeoutError')), timeoutMs);

  const onExternalAbort = () => controller.abort(signal?.reason);
  if (signal) {
    if (signal.aborted) {
      window.clearTimeout(timeoutId);
      throw new DOMException('Aborted', 'AbortError');
    }
    signal.addEventListener('abort', onExternalAbort, { once: true });
  }

  try {
    const response = await fetch(url, {
      method,
      headers: {
        Accept: 'application/json',
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    const contentType = response.headers.get('content-type') ?? '';
    let parsedBody: unknown = null;
    if (contentType.includes('application/json')) {
      parsedBody = await response.json().catch(() => null);
    } else {
      const text = await response.text().catch(() => '');
      parsedBody = text || null;
    }

    if (!response.ok) {
      if (isErrorEnvelope(parsedBody)) {
        const err = parsedBody.error;
        throw new ApiClientError({
          status: response.status,
          code: err.code || `HTTP_${response.status}`,
          message: formatFriendlyHttpMessage(response.status, err.message),
          details: Array.isArray(err.details) ? err.details : [],
          requestId: err.request_id,
        });
      }

      const rawMessage =
        typeof parsedBody === 'object' && parsedBody !== null && 'detail' in parsedBody
          ? String((parsedBody as { detail: unknown }).detail)
          : typeof parsedBody === 'string'
            ? parsedBody
            : '';

      throw new ApiClientError({
        status: response.status,
        code: `HTTP_${response.status}`,
        message: formatFriendlyHttpMessage(response.status, rawMessage),
        requestId: response.headers.get('X-Request-ID') ?? undefined,
      });
    }

    return parsedBody as T;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw err;
    }
    if (err instanceof DOMException && err.name === 'TimeoutError') {
      throw new ApiClientError({
        status: 504,
        code: 'CLIENT_TIMEOUT',
        message: 'The request timed out while waiting for the backend.',
      });
    }
    throw new ApiClientError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: 'Unable to reach the Jira Copilot backend. Check that the API server is running.',
    });
  } finally {
    window.clearTimeout(timeoutId);
    if (signal) {
      signal.removeEventListener('abort', onExternalAbort);
    }
  }
}
