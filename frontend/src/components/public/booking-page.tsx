"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { publicFetch } from "@/lib/public-api";
import type { PublicBookingInfo } from "@/lib/types";

type Step = "service" | "date" | "slot" | "details" | "done";

function formatDay(d: Date) {
  return d.toISOString().slice(0, 10);
}

function addDays(d: Date, n: number) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

export function BookingPage({ slug }: { slug: string }) {
  const [info, setInfo] = useState<PublicBookingInfo | null>(null);
  const [loadError, setLoadError] = useState("");
  const [step, setStep] = useState<Step>("service");
  const [service, setService] = useState("");
  const [day, setDay] = useState(() => formatDay(new Date()));
  const [slots, setSlots] = useState<string[]>([]);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [selectedSlot, setSelectedSlot] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    publicFetch<PublicBookingInfo>(`/booking/${slug}`)
      .then((data) => {
        setInfo(data);
        if (data.services.length === 1) {
          setService(data.services[0].name);
        }
      })
      .catch((e: Error) => setLoadError(e.message || "Booking page not found"));
  }, [slug]);

  const dayOptions = useMemo(() => {
    const out: { value: string; label: string }[] = [];
    const start = new Date();
    for (let i = 0; i < 14; i++) {
      const d = addDays(start, i);
      out.push({
        value: formatDay(d),
        label: d.toLocaleDateString(undefined, {
          weekday: "short",
          month: "short",
          day: "numeric",
        }),
      });
    }
    return out;
  }, []);

  const loadSlots = useCallback(async () => {
    if (!service || !day) return;
    setSlotsLoading(true);
    setSelectedSlot("");
    try {
      const data = await publicFetch<{ slots: string[] }>(
        `/booking/${slug}/slots?day=${day}&service=${encodeURIComponent(service)}`
      );
      setSlots(data.slots);
    } catch {
      setSlots([]);
    } finally {
      setSlotsLoading(false);
    }
  }, [slug, service, day]);

  useEffect(() => {
    if (step === "slot" || step === "details") {
      loadSlots();
    }
  }, [step, loadSlots]);

  async function handleBook() {
    if (!consent) {
      setSubmitError("Please accept the consent checkbox (DPDP).");
      return;
    }
    if (!name.trim() || !phone.trim()) {
      setSubmitError("Name and phone are required.");
      return;
    }
    setSubmitting(true);
    setSubmitError("");
    try {
      await publicFetch(`/booking/${slug}`, {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim(),
          phone: phone.trim(),
          service,
          start: selectedSlot,
          consent: true,
        }),
      });
      setStep("done");
    } catch (e) {
      setSubmitError(e instanceof Error ? e.message : "Booking failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (loadError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep px-4">
        <p className="text-text-muted">{loadError}</p>
      </div>
    );
  }

  if (!info) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep">
        <p className="text-text-muted animate-pulse">Loading…</p>
      </div>
    );
  }

  const selectedService = info.services.find((s) => s.name === service);

  return (
    <div className="min-h-screen bg-navy-deep px-4 py-10">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="mx-auto max-w-md rounded-card-lg border border-border-hairline bg-navy-base/80 p-6 backdrop-blur-xl"
      >
        <header className="mb-6 text-center">
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-text-muted">
            Book appointment
          </p>
          <h1 className="font-heading text-2xl font-bold text-gradient">
            {info.businessName}
          </h1>
        </header>

        {step === "done" ? (
          <div className="text-center space-y-3">
            <p className="text-lg font-medium text-status-green">You&apos;re booked!</p>
            <p className="text-sm text-text-secondary">
              {service} ·{" "}
              {new Date(selectedSlot).toLocaleString(undefined, {
                dateStyle: "medium",
                timeStyle: "short",
              })}
            </p>
            <p className="text-xs text-text-muted">
              A reminder will be sent before your appointment.
            </p>
          </div>
        ) : (
          <>
            {step === "service" && (
              <div className="space-y-3">
                <p className="text-sm text-text-muted">Choose a service</p>
                {info.services.map((s) => (
                  <button
                    key={s.name}
                    type="button"
                    onClick={() => {
                      setService(s.name);
                      setStep("date");
                    }}
                    className="w-full rounded-card border border-border-hairline bg-navy-deep/50 px-4 py-3 text-left text-sm transition-colors hover:border-accent-royal/40"
                  >
                    <span className="font-medium">{s.name}</span>
                    <span className="ml-2 text-text-muted">{s.durationMinutes} min</span>
                  </button>
                ))}
              </div>
            )}

            {step === "date" && (
              <div className="space-y-3">
                <button
                  type="button"
                  className="text-xs text-accent-cyan"
                  onClick={() => setStep("service")}
                >
                  ← Change service
                </button>
                <p className="text-sm text-text-muted">
                  {service} · pick a date
                </p>
                <div className="grid grid-cols-2 gap-2">
                  {dayOptions.map((d) => (
                    <button
                      key={d.value}
                      type="button"
                      onClick={() => {
                        setDay(d.value);
                        setStep("slot");
                      }}
                      className="rounded-card border border-border-hairline px-3 py-2 text-xs hover:border-accent-royal/40"
                    >
                      {d.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {step === "slot" && (
              <div className="space-y-3">
                <button
                  type="button"
                  className="text-xs text-accent-cyan"
                  onClick={() => setStep("date")}
                >
                  ← Change date
                </button>
                <p className="text-sm text-text-muted">
                  Available times · {day}
                </p>
                {slotsLoading ? (
                  <p className="text-xs text-text-muted animate-pulse">Loading slots…</p>
                ) : slots.length === 0 ? (
                  <p className="text-xs text-text-muted">No slots available this day.</p>
                ) : (
                  <div className="grid grid-cols-3 gap-2">
                    {slots.map((s) => (
                      <button
                        key={s}
                        type="button"
                        onClick={() => {
                          setSelectedSlot(s);
                          setStep("details");
                        }}
                        className="rounded-card border border-border-hairline px-2 py-2 text-xs hover:border-accent-royal/40"
                      >
                        {new Date(s).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {step === "details" && (
              <div className="space-y-3">
                <button
                  type="button"
                  className="text-xs text-accent-cyan"
                  onClick={() => setStep("slot")}
                >
                  ← Change time
                </button>
                <p className="text-sm text-text-secondary">
                  {service}
                  {selectedService ? ` (${selectedService.durationMinutes} min)` : ""} ·{" "}
                  {new Date(selectedSlot).toLocaleString(undefined, {
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </p>
                <input
                  placeholder="Full name *"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
                <input
                  placeholder="Phone *"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
                <input
                  placeholder="Email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm"
                />
                <label className="flex items-start gap-2 text-xs text-text-secondary">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>
                    I consent to my personal data being processed for this booking (DPDP).
                  </span>
                </label>
                {submitError && (
                  <p className="text-xs text-status-red">{submitError}</p>
                )}
                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleBook}
                  className="w-full rounded-card bg-accent-gradient py-2.5 text-sm font-medium text-navy-deep disabled:opacity-50"
                >
                  {submitting ? "Booking…" : "Confirm booking"}
                </button>
              </div>
            )}
          </>
        )}
      </motion.div>
    </div>
  );
}
