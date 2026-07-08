/** First-run & setup progress — skippable, persisted locally. */

import { getPref, setPref } from "@/lib/user-prefs";

const SKIP_ALL_KEY = "onboarding_skip_all";
const HINT_PREFIX = "onboarding_hint_";
const TOUR_PREFIX = "onboarding_tour_";
const CHECKLIST_KEY = "setup_checklist_done";
const CHECKLIST_DISMISSED_KEY = "setup_checklist_dismissed";

export function isOnboardingSkipped(): boolean {
  return getPref(SKIP_ALL_KEY, false);
}

export function skipAllOnboarding(): void {
  setPref(SKIP_ALL_KEY, true);
}

export function isHintDismissed(moduleId: string): boolean {
  if (isOnboardingSkipped()) return true;
  return getPref(`${HINT_PREFIX}${moduleId}`, false);
}

export function dismissHint(moduleId: string): void {
  setPref(`${HINT_PREFIX}${moduleId}`, true);
}

export function isTourDismissed(moduleId: string): boolean {
  if (isOnboardingSkipped()) return true;
  return getPref(`${TOUR_PREFIX}${moduleId}`, false);
}

export function dismissTour(moduleId: string): void {
  setPref(`${TOUR_PREFIX}${moduleId}`, true);
}

export type ChecklistStepId =
  | "client"
  | "integrations"
  | "contacts"
  | "deal"
  | "content"
  | "strategist"
  | "approvals";

export function getChecklistDone(): Partial<Record<ChecklistStepId, boolean>> {
  return getPref(CHECKLIST_KEY, {});
}

export function setChecklistStep(id: ChecklistStepId, done: boolean): void {
  const prev = getChecklistDone();
  setPref(CHECKLIST_KEY, { ...prev, [id]: done });
}

export function isChecklistDismissed(): boolean {
  return getPref(CHECKLIST_DISMISSED_KEY, false);
}

export function dismissChecklist(): void {
  setPref(CHECKLIST_DISMISSED_KEY, true);
}

/** Resolve module id from pathname for hints/tours. */
export function moduleIdFromPath(pathname: string): string | null {
  if (pathname === "/") return "dashboard";
  const base = pathname.split("/").filter(Boolean)[0];
  const map: Record<string, string> = {
    contacts: "contacts",
    deals: "deals",
    content: "content",
    strategist: "strategist",
    memory: "memory",
    brain: "brain",
    campaigns: "campaigns",
    ads: "ads",
    analytics: "analytics",
    forms: "forms",
    email: "email",
    funnels: "funnels",
    workflows: "workflows",
    tasks: "tasks",
    approvals: "approvals",
    inbox: "inbox",
    social: "social",
    reviews: "reviews",
    seo: "seo",
    reports: "reports",
    settings: "settings",
    clients: "clients",
  };
  return map[base] ?? null;
}
