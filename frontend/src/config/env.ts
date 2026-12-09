/**
 * Centralized frontend environment configuration.
 * Secrets must NEVER be placed in VITE_* variables.
 * Production builds always use the real backend.
 */
export const env = {
  /** Base URL for the FastAPI backend (no trailing slash). */
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, ''),

  /**
   * Explicit development-only toggle for mock services.
   * Production builds never use mock mode.
   */
  useMockApi: import.meta.env.DEV && import.meta.env.VITE_USE_MOCK_API === 'true',

  /** Whether the app is running in development mode. */
  isDev: import.meta.env.DEV,
} as const;
