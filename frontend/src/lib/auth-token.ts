/** Access token in memory with sessionStorage fallback for reloads and e2e. */
const STORAGE_KEY = "novaro_access_token";

let accessToken: string | null = null;

function readStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
  if (typeof window === "undefined") return;
  try {
    if (token) sessionStorage.setItem(STORAGE_KEY, token);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    /* private browsing / storage disabled */
  }
}

export function getAccessToken(): string | null {
  if (accessToken) return accessToken;
  accessToken = readStoredToken();
  return accessToken;
}

export function authHeaders(): Record<string, string> {
  const token = getAccessToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}
