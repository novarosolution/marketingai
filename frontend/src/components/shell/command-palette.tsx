"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type {
  AIProposal,
  AssistantCommandResponse,
  Paginated,
} from "@/lib/types";
import { AiAnswerBody } from "@/components/ai/ai-answer-body";
import { AiFeedbackBar } from "@/components/ai/ai-feedback-bar";
import { AiToolsUsed } from "@/components/ai/ai-tools-used";
import { cn } from "@/lib/cn";
import {
  filterPages,
  filterQuickActions,
  useGlobalSearch,
  type SearchResultItem,
} from "@/hooks/use-global-search";
import { pushRecentSearch, readRecentSearches } from "@/lib/search-recent";
import { SUGGESTED_PAGES } from "@/lib/quick-actions";

type PaletteRow = SearchResultItem & {
  groupId: string;
  groupLabel: string;
};

type PaletteContextValue = {
  open: boolean;
  setOpen: (open: boolean) => void;
};

const PaletteContext = createContext<PaletteContextValue>({
  open: false,
  setOpen: () => {},
});

export function useCommandPalette() {
  return useContext(PaletteContext);
}

export function CommandPaletteProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <PaletteContext.Provider value={{ open, setOpen }}>
      {children}
      <CommandPaletteDialog open={open} onClose={() => setOpen(false)} />
    </PaletteContext.Provider>
  );
}

function CommandPaletteDialog({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const router = useRouter();
  const { clientId, setClientId } = useClient();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const [recent, setRecent] = useState<SearchResultItem[]>([]);
  const [mode, setMode] = useState<"search" | "assistant">("search");
  const [reply, setReply] = useState<string | null>(null);
  const [lastAskPrompt, setLastAskPrompt] = useState("");
  const [toolsUsed, setToolsUsed] = useState<string[]>([]);
  const [proposals, setProposals] = useState<AssistantCommandResponse["proposedActions"]>([]);
  const listRef = useRef<HTMLDivElement>(null);

  const q = query.trim();
  const globalQ = useGlobalSearch(q, open && mode === "search");
  const pageItems = useMemo(() => filterPages(q), [q]);
  const actionItems = useMemo(() => filterQuickActions(q), [q]);

  const grouped = useMemo(() => {
    const sections: { id: string; label: string; items: SearchResultItem[] }[] = [];

    if (!q && recent.length) {
      sections.push({ id: "recent", label: "Recent", items: recent });
    }

    if (actionItems.length) {
      sections.push({ id: "actions", label: "Quick actions", items: actionItems });
    }

    if (!q) {
      sections.push({
        id: "suggested",
        label: "Suggested",
        items: SUGGESTED_PAGES.map((p) => ({
          id: p.href,
          label: p.label,
          subtitle: p.hint,
          href: p.href,
        })),
      });
    }

    if (pageItems.length) {
      sections.push({ id: "pages", label: "Pages", items: pageItems });
    }

    for (const g of globalQ.data ?? []) {
      if (g.items.length) sections.push(g);
    }

    return sections;
  }, [actionItems, globalQ.data, pageItems, q, recent]);

  const flatRows: PaletteRow[] = useMemo(
    () =>
      grouped.flatMap((g) =>
        g.items.map((item) => ({
          ...item,
          groupId: g.id,
          groupLabel: g.label,
        }))
      ),
    [grouped]
  );

  useEffect(() => {
    setActiveIndex(0);
  }, [q, grouped.length]);

  useEffect(() => {
    if (open) setRecent(readRecentSearches());
  }, [open]);

  const { data: pendingProposals } = useQuery({
    queryKey: ["ai-proposals", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AIProposal>>("/ai/proposals", {
        params: { clientId, status: "pending", pageSize: 5 },
      });
      return data.items;
    },
    enabled: open && !!clientId && !q,
  });

  const ask = useMutation({
    mutationFn: async (message: string) => {
      const { data } = await api.post<AssistantCommandResponse>(
        "/ai/assistant/command",
        { message, clientId: clientId || undefined }
      );
      return data;
    },
    onSuccess: (data) => {
      setReply(data.reply);
      setProposals(data.proposedActions);
      setToolsUsed(data.toolsUsed ?? []);
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      if (data.proposedActions.length) {
        toast(`${data.proposedActions.length} action(s) awaiting approval`, "success");
      }
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const approve = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/ai/proposals/${id}/approve`, { note: "" });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-proposals"] });
      toast("Approved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  const reset = useCallback(() => {
    setQuery("");
    setMode("search");
    setReply(null);
    setProposals([]);
    setActiveIndex(0);
  }, []);

  useEffect(() => {
    if (!open) reset();
  }, [open, reset]);

  const runRow = useCallback(
    (row: PaletteRow) => {
      if (row.meta?.requiresClient === "1" && !clientId) {
        toast("Select a client first", "error");
        router.push("/clients");
        onClose();
        return;
      }
      if (row.meta?.clientId) {
        setClientId(row.meta.clientId);
      }
      pushRecentSearch({
        id: row.id,
        group: row.groupId,
        label: row.label,
        subtitle: row.subtitle,
        href: row.href,
      });
      router.push(row.href);
      onClose();
    },
    [clientId, onClose, router, setClientId, toast]
  );

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, Math.max(flatRows.length - 1, 0)));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (flatRows[activeIndex]) {
        runRow(flatRows[activeIndex]);
        return;
      }
      if (q.startsWith("?") || q.startsWith("ask ")) {
        const prompt = q.replace(/^\?\s*/, "").replace(/^ask\s+/i, "").trim();
        if (prompt) {
          setMode("assistant");
          setLastAskPrompt(prompt);
          ask.mutate(prompt);
        }
      } else if (q.length >= 2 && flatRows[0]) {
        runRow(flatRows[0]);
      }
    }
  };

  useEffect(() => {
    const el = listRef.current?.querySelector(`[data-row-index="${activeIndex}"]`);
    el?.scrollIntoView({ block: "nearest" });
  }, [activeIndex]);

  if (!open) return null;

  let rowCounter = 0;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center bg-[var(--modal-backdrop)] p-4 pt-[10vh] backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-card-lg border border-border-hairline bg-navy-base shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label="Global search"
        data-testid="command-palette"
      >
        <div className="flex items-center gap-2 border-b border-border-hairline px-4 py-3">
          <svg className="h-4 w-4 shrink-0 text-accent-cyan" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden>
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setMode("search");
            }}
            onKeyDown={handleKeyDown}
            placeholder="Search contacts, deals, pages… (type ? to ask AI)"
            className="flex-1 bg-transparent text-base text-text-primary outline-none placeholder:text-text-muted md:text-sm"
            aria-label="Search"
            data-testid="command-palette-input"
          />
          <kbd className="hidden rounded border border-border-hairline px-1.5 py-0.5 text-[10px] text-text-muted sm:inline">
            ⌘K
          </kbd>
        </div>

        <div ref={listRef} className="max-h-[55vh] overflow-y-auto p-2" role="listbox">
          {globalQ.isFetching && q.length >= 2 && (
            <p className="px-3 py-2 type-caption text-text-muted animate-pulse">Searching…</p>
          )}

          {mode === "assistant" && (ask.isPending || reply) && (
            <div className="mb-3 rounded-card border border-accent-royal/30 bg-navy-deep/50 p-3 text-sm">
              {ask.isPending ? (
                <p className="text-text-muted animate-pulse">Thinking…</p>
              ) : (
                <>
                  <AiAnswerBody
                    content={reply || ""}
                    clientId={clientId}
                    onContentChange={setReply}
                    onRegenerate={() => lastAskPrompt && ask.mutate(lastAskPrompt)}
                    showActions={!!reply}
                  />
                  <AiToolsUsed tools={toolsUsed} className="mt-2" />
                  {proposals.length > 0 && (
                    <ul className="mt-3 space-y-1 border-t border-border-hairline pt-2">
                      {proposals.map((p) => (
                        <li key={p._id} className="flex items-center justify-between gap-2 text-xs">
                          <span>
                            {p.label} <span className="text-text-muted">({p.risk})</span>
                          </span>
                          <button type="button" className="text-accent-cyan" onClick={() => approve.mutate(p._id)}>
                            Approve
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                  {reply && (
                    <AiFeedbackBar
                      className="mt-2"
                      content={reply}
                      feature="assistant_command"
                      prompt={lastAskPrompt}
                      clientId={clientId}
                    />
                  )}
                </>
              )}
            </div>
          )}

          {!q && pendingProposals && pendingProposals.length > 0 && (
            <div className="mb-2">
              <p className="px-2 py-1 type-micro uppercase tracking-wide text-text-muted">
                Pending AI actions
              </p>
              {pendingProposals.map((p) => (
                <button
                  key={p._id}
                  type="button"
                  className="flex w-full items-center justify-between rounded-card px-3 py-2 text-left text-sm hover:bg-navy-deep/60"
                  onClick={() => approve.mutate(p._id)}
                >
                  <span>{p.action.label}</span>
                  <span className="text-[10px] text-status-amber">{p.action.risk}</span>
                </button>
              ))}
            </div>
          )}

          {grouped.map((section) => (
            <div key={section.id} className="mb-2" data-testid={`search-group-${section.id}`}>
              <p className="px-2 py-1 type-micro uppercase tracking-wide text-text-muted">
                {section.label}
              </p>
              {section.items.map((item) => {
                const index = rowCounter++;
                const active = index === activeIndex;
                return (
                  <button
                    key={`${section.id}-${item.id}`}
                    type="button"
                    role="option"
                    aria-selected={active}
                    data-row-index={index}
                    data-testid={`search-result-${section.id}-${item.id}`}
                    className={cn(
                      "flex w-full items-center justify-between gap-2 rounded-card px-3 py-2.5 text-left text-sm",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan",
                      active ? "bg-accent-royal/15 text-text-primary" : "hover:bg-navy-deep/60"
                    )}
                    onMouseEnter={() => setActiveIndex(index)}
                    onClick={() =>
                      runRow({
                        ...item,
                        groupId: section.id,
                        groupLabel: section.label,
                      })
                    }
                  >
                    <span className="min-w-0 truncate font-medium">{item.label}</span>
                    {item.subtitle && (
                      <span className="shrink-0 type-caption text-text-muted">{item.subtitle}</span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}

          {q.length >= 2 && !globalQ.isFetching && flatRows.length === 0 && (
            <p className="px-3 py-6 text-center type-caption text-text-muted">
              No results for &ldquo;{q}&rdquo;. Try ? to ask AI.
            </p>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-border-hairline px-4 py-2 type-micro text-text-muted">
          <span>↑↓ navigate · Enter open · ? ask AI</span>
          <span className="hidden sm:inline">Esc close</span>
        </div>
      </div>
    </div>
  );
}
