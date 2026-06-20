"use client";

import { useCallback, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { publicFetch } from "@/lib/public-api";
import { trackFunnelEvent } from "@/lib/session";
import type { LandingPage, LeadForm } from "@/lib/types";
import { FormRenderer } from "./form-renderer";
import { EmptyState } from "@/components/ui/empty-state";

function BlockView({
  block,
  form,
  theme,
}: {
  block: LandingPage["blocks"][0];
  form?: LeadForm | null;
  theme: LandingPage["theme"];
}) {
  const p = block.props;
  switch (block.type) {
    case "hero":
      return (
        <section className="py-16 text-center">
          <h1
            className="font-heading text-3xl font-bold md:text-5xl"
            style={{ color: theme.accent }}
          >
            {p.headline}
          </h1>
          {p.subheadline && (
            <p className="mx-auto mt-4 max-w-2xl text-lg text-text-secondary">
              {p.subheadline}
            </p>
          )}
          {p.ctaText && (
            <p
              className="mt-6 inline-block rounded-full px-4 py-1 text-sm font-medium"
              style={{ backgroundColor: `${theme.primaryColor}33`, color: theme.accent }}
            >
              {p.ctaText}
            </p>
          )}
        </section>
      );
    case "text":
      return (
        <section className="py-8">
          <p className="mx-auto max-w-2xl text-center text-text-secondary leading-relaxed">
            {p.content}
          </p>
        </section>
      );
    case "image":
      return (
        <section className="py-8 text-center">
          {p.url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={p.url}
              alt={p.alt || ""}
              className="mx-auto max-h-80 rounded-card-lg object-cover"
            />
          ) : (
            <div className="mx-auto flex h-48 max-w-xl items-center justify-center rounded-card-lg border border-dashed border-border-hairline text-text-muted">
              {p.alt || "Image"}
            </div>
          )}
          {p.caption && (
            <p className="mt-2 text-xs text-text-muted">{p.caption}</p>
          )}
        </section>
      );
    case "form":
      if (!form) {
        return (
          <p className="py-8 text-center text-text-muted">Form not configured</p>
        );
      }
      return (
        <section className="py-8">
          <div className="mx-auto max-w-md rounded-card-lg border border-border-hairline bg-navy-base/60 p-6 backdrop-blur">
            <FormRenderer form={form} headline={p.headline} />
          </div>
        </section>
      );
    case "cta":
      return (
        <section className="py-12 text-center">
          <h2 className="font-heading text-2xl font-semibold text-text-primary">
            {p.headline}
          </h2>
          {p.buttonUrl && (
            <a
              href={p.buttonUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-4 inline-block rounded-card px-6 py-3 font-heading text-sm font-semibold text-navy-deep"
              style={{ background: `linear-gradient(135deg, ${theme.primaryColor}, ${theme.accent})` }}
            >
              {p.buttonText || "Learn more"}
            </a>
          )}
        </section>
      );
    default:
      return null;
  }
}

function ExitIntentPopup({
  form,
  settings,
  onClose,
}: {
  form: LeadForm;
  settings: LeadForm["settings"];
  onClose: () => void;
}) {
  return (
    <motion.div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-deep/80 p-4 backdrop-blur-sm"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
    >
      <motion.div
        className="relative w-full max-w-md rounded-card-lg border border-accent-royal/30 bg-navy-base p-6 shadow-glow"
        initial={{ scale: 0.95, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.95, y: 20 }}
        data-testid="exit-intent-popup"
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-3 top-3 text-text-muted hover:text-text-primary"
          aria-label="Close"
        >
          ✕
        </button>
        <h3 className="font-heading text-lg font-semibold text-text-primary pr-6">
          {settings.exitIntentTitle}
        </h3>
        <p className="mt-2 text-sm text-text-secondary">{settings.exitIntentBody}</p>
        <div className="mt-4">
          <FormRenderer form={form} onSuccess={onClose} />
        </div>
      </motion.div>
    </motion.div>
  );
}

export function LandingPageView({ page, form }: { page: LandingPage; form?: LeadForm | null }) {
  const [showExit, setShowExit] = useState(false);
  const [exitShown, setExitShown] = useState(false);
  const linkedForm = form;

  const handleMouseLeave = useCallback(
    (e: MouseEvent) => {
      if (exitShown || !linkedForm?.settings.exitIntentEnabled) return;
      if (e.clientY <= 0) {
        setShowExit(true);
        setExitShown(true);
      }
    },
    [exitShown, linkedForm?.settings.exitIntentEnabled]
  );

  useEffect(() => {
    document.addEventListener("mouseleave", handleMouseLeave);
    return () => document.removeEventListener("mouseleave", handleMouseLeave);
  }, [handleMouseLeave]);

  const theme = page.theme;
  const heroBlock = page.blocks.find((b) => b.type === "hero");
  const heroHeadline = heroBlock?.props.headline as string | undefined;

  return (
    <div
      className="min-h-screen"
      style={{ backgroundColor: theme.background }}
      data-testid="landing-page-view"
    >
      {heroHeadline && (
        <header
          className="sticky top-0 z-30 border-b border-border-hairline/30 backdrop-blur-md px-4 py-3"
          style={{ backgroundColor: `${theme.background}ee` }}
        >
          <p
            className="mx-auto max-w-4xl truncate text-center font-heading text-sm font-semibold sm:text-base"
            style={{ color: theme.accent }}
          >
            {heroHeadline}
          </p>
        </header>
      )}
      <main id="main-content" className="mx-auto max-w-4xl px-4 pb-16 pt-4 sm:pt-8">
        {page.blocks.map((block) => {
          const blockForm =
            block.type === "form"
              ? linkedForm
              : null;
          return (
            <BlockView
              key={block.id}
              block={block}
              form={blockForm}
              theme={theme}
            />
          );
        })}
      </main>
      <AnimatePresence>
        {showExit && linkedForm && (
          <ExitIntentPopup
            form={linkedForm}
            settings={linkedForm.settings}
            onClose={() => setShowExit(false)}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

export function LandingPageLoader({
  slug,
  funnelId,
  funnelStep = 0,
}: {
  slug: string;
  funnelId?: string;
  funnelStep?: number;
}) {
  const [page, setPage] = useState<LandingPage | null>(null);
  const [form, setForm] = useState<LeadForm | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    publicFetch<LandingPage>(`/landing-pages/${slug}`)
      .then(async (p) => {
        setPage(p);
        const formBlock = p.blocks.find((b) => b.type === "form");
        const fid = formBlock?.props.formId || p.formId;
        if (fid) {
          const f = await publicFetch<LeadForm>(`/forms/${fid}`);
          setForm(f);
        }
        if (funnelId) {
          await trackFunnelEvent({
            funnelId,
            stepIndex: funnelStep,
            event: "view",
          });
        }
      })
      .catch((e) => setError(e.message));
  }, [slug, funnelId, funnelStep]);

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep px-4" data-testid="landing-page-error">
        <EmptyState icon="search" title="Page not found" description={error} className="max-w-md w-full" />
      </div>
    );
  }
  if (!page) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep" data-testid="landing-page-loading">
        <div
          className="h-10 w-10 animate-spin rounded-full border-2 border-accent-cyan border-t-transparent"
          role="status"
          aria-label="Loading"
        />
      </div>
    );
  }
  return <LandingPageView page={page} form={form} />;
}
