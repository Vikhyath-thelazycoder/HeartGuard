/** Fetch wrapper for the local HeartGuard API (JSON only, same origin). */

export class ApiError extends Error {
  constructor(kind, status, body) {
    super(kind);
    this.kind = kind; // 'offline' | 'invalid' | 'unavailable' | 'failed'
    this.status = status;
    this.body = body;
  }
}

const TIMEOUT_MS = 65000; // Allow a sleeping host to start on the first request.

export async function api(path, { method = 'GET', body, fetchImpl = globalThis.fetch } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetchImpl(path, {
      method,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
      credentials: 'same-origin',
    });
  } catch {
    throw new ApiError('offline', 0, null);
  } finally {
    clearTimeout(timer);
  }
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (response.ok) return data;
  if (response.status === 422) throw new ApiError('invalid', 422, data);
  if (response.status === 404 || response.status === 503) throw new ApiError('unavailable', response.status, data);
  throw new ApiError('failed', response.status, data);
}
