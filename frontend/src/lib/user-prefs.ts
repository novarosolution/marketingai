/** Persist last-used form choices so users type less. */

const PREFIX = "novaro_pref_";

export function getPref<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = localStorage.getItem(`${PREFIX}${key}`);
    if (raw == null) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function setPref<T>(key: string, value: T): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(`${PREFIX}${key}`, JSON.stringify(value));
  } catch {
    /* quota / private mode */
  }
}

export const PREF_KEYS = {
  contactStage: "contact_lifecycle_stage",
  contactSource: "contact_source",
  dealStage: "deal_stage",
  contentPlatform: "content_platform",
  contentDay: "content_day",
} as const;

export const INDUSTRY_SUGGESTIONS = [
  "Healthcare",
  "Real estate",
  "E-commerce",
  "Education",
  "Hospitality",
  "Professional services",
  "Fitness & wellness",
  "Automotive",
  "Finance",
  "Technology",
] as const;

export const CONTACT_SOURCE_SUGGESTIONS = [
  "Referral",
  "Website",
  "Meta ads",
  "Google ads",
  "Walk-in",
  "WhatsApp",
  "Event",
] as const;
