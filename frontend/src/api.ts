import { Capacitor } from "@capacitor/core";

const TOKEN_KEY = "sentinel_ai_token";
const USER_KEY = "sentinel_ai_user";

// Configurable backend origin for Capacitor Android APK & split frontend/backend cloud deploys.
// Empty string means same-origin (used when FastAPI serves frontend/dist or via Vite proxy).
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

export function resolveApiUrl(path: string): string {
  if (!path) return path;
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : "/" + path}`;
}

export interface AuthUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  badge_number: string;
  unit: string;
  role: string;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setAuth(token: string, user: AuthUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function parseJsonSafely<T>(res: Response, endpoint: string): Promise<T> {
  const contentType = (res.headers.get("content-type") || "").toLowerCase();
  const rawText = await res.text();
  const trimmed = rawText.trimStart();

  const looksLikeHtml =
    contentType.includes("text/html") ||
    /^<!doctype\s+html/i.test(trimmed) ||
    /^<html[\s>]/i.test(trimmed);

  if (looksLikeHtml) {
    if (Capacitor.isNativePlatform() && !API_BASE_URL) {
      throw new Error(
        "Backend server URL is not configured in this APK build (VITE_API_BASE_URL is empty). " +
          "Deploy the Sentinel AI backend over HTTPS and rebuild the APK with your live server URL."
      );
    }
    throw new Error(
      `The server returned an HTML page instead of JSON for ${endpoint} (HTTP ${res.status}). ` +
        "Verify that the Sentinel AI backend is running and VITE_API_BASE_URL points to the live API server."
    );
  }

  if (!trimmed) {
    throw new Error(`Empty response received from server for ${endpoint} (HTTP ${res.status}).`);
  }

  try {
    return JSON.parse(rawText) as T;
  } catch {
    throw new Error(
      `Invalid JSON response received from ${endpoint} (HTTP ${res.status}). Please confirm the backend service is reachable.`
    );
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  if (Capacitor.isNativePlatform() && !API_BASE_URL) {
    throw new Error(
      "Backend server URL is not configured in this APK build (VITE_API_BASE_URL is empty). " +
        "Deploy the backend online (e.g. Render + Neon) and rebuild the APK with that HTTPS URL."
    );
  }

  const token = getToken();
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const url = resolveApiUrl(path);
  let res: Response;
  try {
    res = await fetch(url, { ...options, headers });
  } catch {
    throw new Error(
      "Unable to reach the Sentinel AI server. Check your internet connection — if using a free cloud tier, the server may be waking up (retry in 30s)."
    );
  }

  if (res.status === 401 && !path.includes("/api/auth/login")) {
    clearAuth();
    window.dispatchEvent(new Event("sentinel:logout"));
    throw new Error("Session expired. Please sign in again.");
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await parseJsonSafely<{ detail?: string }>(res, path);
      detail = err.detail || detail;
    } catch (parseErr: any) {
      detail = parseErr?.message || detail;
    }
    throw new Error(detail);
  }

  return parseJsonSafely<T>(res, path);
}

export async function downloadAuthenticatedFile(path: string, fallbackFilename: string) {
  if (Capacitor.isNativePlatform() && !API_BASE_URL) {
    throw new Error(
      "Backend server URL is not configured in this APK build (VITE_API_BASE_URL is empty)."
    );
  }
  const token = getToken();
  const res = await fetch(resolveApiUrl(path), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const cd = res.headers.get("Content-Disposition") || "";
  const match = cd.match(/filename="?([^";]+)"?/i);
  const fname = match ? match[1] : fallbackFilename;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fname;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function formatTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    const d = new Date(iso.endsWith("Z") ? iso : iso + "Z");
    return d.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function humanize(s?: string): string {
  if (!s) return "—";
  return s.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());
}
