"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { publicFetch } from "@/lib/public-api";
import type { PublicBookingInfo } from "@/lib/types";
import { PublicPageShell } from "@/components/public/public-page-shell";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";

type Step = "service" | "date" | "slot" | "details" | "done";

const STEPS: Step[] = ["service", "date", "slot", "details"];

function formatDay(d: Date) {
  return d.toISOString().slice(0, 10);
}

function addDays(d: Date, n: number) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

function stepIndex(step: Step) {
  if (step === "done") return STEPS.length;
  return STEPS.indexOf(step);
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
      setSubmitError("Please accept the consent checkbox to continue.");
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

  const branding = info?.branding
    ? {
        ...info.branding,
        brandName: info.branding.brandName || info.businessName,
      }
    : info
      ? {
          brandName: info.businessName,
          logoUrl: "",
          primaryColor: "#2a6bff",
          accentColor: "#22d3ff",
        }
      : null;

  const accent = branding?.primaryColor || branding?.accentColor || "var(--accent-royal)";
  const currentStep = stepIndex(step);
  const selectedService = info?.services.find((s) => s.name === service);

  return (
    <PublicPageShell
      branding={branding}
      title={info?.businessName}
      subtitle="Book an appointment"
      loading={!info && !loadError}
      error={loadError || null}
      testId="booking-page"
      narrow
    >
      {info && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-card-lg border border-border-hairline bg-navy-base/80 p-5 sm:p-6 backdrop-blur-xl shadow-glow"
        >
          {step !== "done" && (
            <div className="mb-6 flex gap-1" aria-label="Booking progress">
              {STEPS.map((s, i) => (
                <div
                  key={s}
                  className={cn(
                    "h-1 flex-1 rounded-full transition-colors",
                    i <= currentStep ? "opacity-100" : "opacity-30"
                  )}
                  style={{ background: i <= currentStep ? accent : "var(--border-hairline)" }}
                />
              ))}
            </div>
          )}

          <AnimatePresence mode="wait">
            {step === "done" ? (
              <motion.div
                key="done"
                initial={{ opacity: 0, scale: 0.98 }}
                animate={{ opacity: 1, scale: 1 }}
                className="text-center space-y-4 py-4"
                data-testid="booking-success"
              >
                <div
                  className="mx-auto flex h-14 w-14 items-center justify-center rounded-full text-2xl"
                  style={{ background: `${accent}22`, color: accent }}
                  aria-hidden
                >
                  ✓
                </div>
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
              </motion.div>
            ) : (
              <motion.div key={step} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}>
                {step === "service" && (
                  <div className="space-y-3">
                    <p className="text-sm font-medium">Choose a service</p>
                    {info.services.map((s) => (
                      <button
                        key={s.name}
                        type="button"
                        onClick={() => {
                          setService(s.name);
                          setStep("date");
                        }}
                        className="w-full rounded-card border border-border-hairline bg-navy-deep/50 px-4 py-3.5 text-left text-sm transition-colors hover:border-accent-royal/40 min-h-[52px]"
                        data-testid="booking-service"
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
                      className="text-xs text-accent-cyan min-h-[44px]"
                      onClick={() => setStep("service")}
                    >
                      ← Change service
                    </button>
                    <p className="text-sm text-text-muted">
                      {service} · pick a date
                    </p>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {dayOptions.map((d) => (
                        <button
                          key={d.value}
                          type="button"
                          onClick={() => {
                            setDay(d.value);
                            setStep("slot");
                          }}
                          className="rounded-card border border-border-hairline px-3 py-2.5 text-xs hover:border-accent-royal/40 min-h-[44px]"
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
                      className="text-xs text-accent-cyan min-h-[44px]"
                      onClick={() => setStep("date")}
                    >
                      ← Change date
                    </button>
                    <p className="text-sm text-text-muted">Available times · {day}</p>
                    {slotsLoading ? (
                      <p className="text-xs text-text-muted animate-pulse">Loading slots…</p>
                    ) : slots.length === 0 ? (
                      <p className="text-xs text-text-muted">No slots available this day — try another date.</p>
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
                            className="rounded-card border border-border-hairline px-2 py-2.5 text-xs hover:border-accent-royal/40 min-h-[44px]"
                            data-testid="booking-slot"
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
                      className="text-xs text-accent-cyan min-h-[44px]"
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
                      aria-label="Full name"
                      className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm min-h-[44px]"
                    />
                    <input
                      placeholder="Phone *"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      aria-label="Phone"
                      type="tel"
                      className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm min-h-[44px]"
                    />
                    <input
                      placeholder="Email (optional)"
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      aria-label="Email"
                      className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2.5 text-sm min-h-[44px]"
                    />
                    <label className="flex items-start gap-2 text-xs text-text-secondary">
                      <input
                        type="checkbox"
                        checked={consent}
                        onChange={(e) => setConsent(e.target.checked)}
                        className="mt-1 min-w-[16px] min-h-[16px]"
                      />
                      <span>
                        I consent to my personal data being processed for this booking.
                      </span>
                    </label>
                    {submitError && (
                      <p className="text-xs text-status-red" role="alert">
                        {submitError}
                      </p>
                    )}
                    <Btn
                      className="w-full min-h-[48px]"
                      disabled={submitting}
                      loading={submitting}
                      onClick={handleBook}
                      data-testid="booking-submit"
                    >
                      Confirm booking
                    </Btn>
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      )}
    </PublicPageShell>
  );
}
