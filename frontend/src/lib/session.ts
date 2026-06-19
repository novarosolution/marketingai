/** Anonymous session id for funnel conversion tracking. */

export function getSessionId(): string {
  if (typeof window === "undefined") return "";
  let id = sessionStorage.getItem("novaro_sid");
  if (!id) {
    id = `s_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
    sessionStorage.setItem("novaro_sid", id);
  }
  return id;
}

export async function trackFunnelEvent(payload: {
  funnelId: string;
  stepIndex: number;
  event?: "view" | "complete";
  contactId?: string;
}): Promise<void> {
  const sessionId = getSessionId();
  if (!sessionId || !payload.funnelId) return;
  await fetch("/api/public/funnel-events", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      funnelId: payload.funnelId,
      stepIndex: payload.stepIndex,
      sessionId,
      event: payload.event ?? "view",
      contactId: payload.contactId,
    }),
  }).catch(() => {});
}
