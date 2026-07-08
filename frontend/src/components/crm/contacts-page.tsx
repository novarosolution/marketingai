"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import { useClient } from "@/contexts/client-context";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { useDebouncedValue } from "@/hooks/use-debounced-value";
import { useDrawerUrl } from "@/hooks/use-drawer-url";
import { usePermissions } from "@/hooks/use-permissions";
import { useSavedViews } from "@/hooks/use-saved-views";
import type {
  Contact,
  LifecycleStage,
  Paginated,
} from "@/lib/types";
import { formatShortDate } from "@/lib/format";
import { Panel } from "@/components/ui/panel";
import { PageActionsBar } from "@/components/ui/page-shell";
import { Btn } from "@/components/ui/btn";
import { Table } from "@/components/ui/table";
import { ModuleEmptyState } from "@/components/onboarding/module-empty-state";
import { ListToolbar } from "@/components/ui/list-toolbar";
import { Pagination } from "@/components/ui/pagination";
import { useConfirm } from "@/components/ui/modal";
import { QueryError } from "@/components/ui/query-error";
import { LeadStageBadge } from "@/components/ui/status-badge";
import { AsyncContent } from "@/components/ui/loading-state";
import { ContactDrawer } from "@/components/records/contact-drawer";
import {
  CreateContactModal,
  DedupModal,
  FieldBuilderModal,
  ImportMapperModal,
} from "@/components/crm/crm-modals";
import type { AudienceSegment } from "@/lib/types";

const STAGES: LifecycleStage[] = ["lead", "mql", "sql", "customer", "lost"];

type ContactFilters = {
  search: string;
  stage: LifecycleStage | "";
  tag: string;
  ownerFilter: "" | "mine";
  segmentId: string;
  sortBy: string;
};

const SORT_OPTIONS = [
  { value: "score", label: "Score (high → low)" },
  { value: "activity", label: "Last activity" },
  { value: "name", label: "Name (A → Z)" },
  { value: "created", label: "Newest first" },
];

function ScoreBar({ score }: { score: number }) {
  const pct = Math.min(100, Math.max(0, score));
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-navy-base">
        <div
          className="h-full rounded-full bg-accent-gradient"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs tabular-nums text-text-secondary">{score}</span>
    </div>
  );
}



export function ContactsPage() {
  const { clientId } = useClient();
  const { user } = useAuth();
  const { canWrite, canManage } = usePermissions();
  const confirm = useConfirm();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [stage, setStage] = useState<LifecycleStage | "">("");
  const [tag, setTag] = useState("");
  const [ownerFilter, setOwnerFilter] = useState<"" | "mine">("");
  const [segmentId, setSegmentId] = useState("");
  const [page, setPage] = useState(1);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [importOpen, setImportOpen] = useState(false);
  const [dedupOpen, setDedupOpen] = useState(false);
  const [fieldsOpen, setFieldsOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [sortBy, setSortBy] = useState("score");
  const router = useRouter();
  const searchParams = useSearchParams();
  const [bulkDeleting, setBulkDeleting] = useState(false);
  const pageSize = 20;

  const debouncedSearch = useDebouncedValue(search);
  const { views, activeViewId, setActiveViewId, saveView } =
    useSavedViews<ContactFilters>("contacts");

  useEffect(() => {
    if (searchParams.get("create") === "contact" && clientId) {
      setCreateOpen(true);
      router.replace("/contacts", { scroll: false });
    }
  }, [searchParams, clientId, router]);

  useEffect(() => {
    if (activeViewId) {
      const view = views.find((v) => v.id === activeViewId);
      if (view) {
        setSearch(view.filters.search);
        setStage(view.filters.stage);
        setTag(view.filters.tag);
        setOwnerFilter(view.filters.ownerFilter);
        setSegmentId(view.filters.segmentId ?? "");
        setSortBy(view.filters.sortBy ?? "score");
        setPage(1);
      }
    }
  }, [activeViewId, views]);

  const listQueryKey = [
    "contacts",
    clientId,
    debouncedSearch,
    stage,
    tag,
    ownerFilter,
    segmentId,
    sortBy,
    page,
  ];

  const contactDrawer = useDrawerUrl<Contact>({
    paramKey: "contact",
    fetchById: async (id) => {
      const { data } = await api.get<Contact>(`/contacts/${id}`);
      return data;
    },
    enabled: !!clientId,
  });

  const { data: segments } = useQuery({
    queryKey: ["segments", clientId],
    queryFn: async () => {
      const { data } = await api.get<Paginated<AudienceSegment>>("/segments", {
        params: { clientId, pageSize: 100 },
      });
      return data.items;
    },
    enabled: !!clientId,
  });

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: listQueryKey,
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<Contact>>("/contacts", {
        params: {
          clientId,
          page,
          pageSize,
          q: debouncedSearch || undefined,
          lifecycleStage: stage || undefined,
          tag: tag || undefined,
          ownerId: ownerFilter === "mine" && user?._id ? user._id : undefined,
          segmentId: segmentId || undefined,
          sortBy,
        },
      });
      return res;
    },
    enabled: !!clientId,
  });

  const tagOptions = useMemo(() => {
    const tags = new Set<string>();
    data?.items.forEach((c) => c.tags.forEach((t) => tags.add(t)));
    return Array.from(tags).sort();
  }, [data?.items]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (!data?.items.length) return;
    const allSelected = data.items.every((c) => selectedIds.has(c._id));
    if (allSelected) setSelectedIds(new Set());
    else setSelectedIds(new Set(data.items.map((c) => c._id)));
  };

  const bulkDelete = async () => {
    const ok = await confirm({
      title: `Delete ${selectedIds.size} contacts?`,
      message: "This permanently removes selected contacts and their activity. Cannot be undone.",
      confirmLabel: "Delete all",
      variant: "danger",
    });
    if (!ok) return;
    setBulkDeleting(true);
    try {
      await Promise.all(
        Array.from(selectedIds).map((id) => api.delete(`/contacts/${id}`))
      );
      toast(`Deleted ${selectedIds.size} contacts`, "success");
      setSelectedIds(new Set());
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
    } catch (e) {
      toast(getErrorMessage(e), "error");
    } finally {
      setBulkDeleting(false);
    }
  };

  if (!clientId) {
    return (
      <ModuleEmptyState
        preset="no-client"
        action={
          <Link href="/clients">
            <Btn variant="primary">Add a client</Btn>
          </Link>
        }
      />
    );
  }

  const noContactFilters =
    !search && !stage && !tag && !ownerFilter && !segmentId;
  const isFirstRunContacts =
    !isLoading && !isError && noContactFilters && (data?.total ?? 0) === 0;

  return (
    <div className="space-y-5" data-testid="contacts-page">
      {canWrite && (
        <PageActionsBar
          action={
            <div className="flex flex-wrap items-center gap-2">
              <Btn variant="primary" data-testid="add-contact-btn" onClick={() => setCreateOpen(true)}>
                Add contact
              </Btn>
              <div className="relative">
                <Btn variant="ghost" className="text-xs" onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen}>
                  More
                </Btn>
                {moreOpen && (
                  <div className="absolute right-0 top-full z-20 mt-1 w-44 rounded-card border border-border-hairline bg-navy-base py-1 shadow-3">
                    <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setImportOpen(true); setMoreOpen(false); }}>Import CSV</button>
                    {canManage && (
                      <>
                        <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setDedupOpen(true); setMoreOpen(false); }}>Find duplicates</button>
                        <button type="button" className="block w-full px-3 py-2 text-left text-xs hover:bg-navy-raised/60" onClick={() => { setFieldsOpen(true); setMoreOpen(false); }}>Custom fields</button>
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>
          }
        />
      )}
      <Panel padding="none">
        <ListToolbar
          testId="contacts-search"
          search={search}
          onSearchChange={(v) => {
            setSearch(v);
            setPage(1);
          }}
          searchPlaceholder="Search contacts…"
          filters={[
            {
              id: "stage",
              label: "Lifecycle stage",
              value: stage,
              onChange: (v) => {
                setStage(v as LifecycleStage | "");
                setPage(1);
              },
              options: [
                { value: "", label: "All stages" },
                ...STAGES.map((s) => ({ value: s, label: s.toUpperCase() })),
              ],
            },
            {
              id: "tag",
              label: "Tag",
              value: tag,
              onChange: (v) => {
                setTag(v);
                setPage(1);
              },
              options: [
                { value: "", label: "All tags" },
                ...tagOptions.map((t) => ({ value: t, label: t })),
              ],
            },
            {
              id: "segment",
              label: "Segment",
              value: segmentId,
              onChange: (v) => {
                setSegmentId(v);
                setPage(1);
              },
              options: [
                { value: "", label: "All contacts" },
                ...(segments ?? []).map((s) => ({ value: s._id, label: s.name })),
              ],
            },
            {
              id: "owner",
              label: "Owner",
              value: ownerFilter,
              onChange: (v) => {
                setOwnerFilter(v as "" | "mine");
                setPage(1);
              },
              options: [
                { value: "", label: "All owners" },
                { value: "mine", label: "Assigned to me" },
              ],
            },
          ]}
          sort={sortBy}
          sortOptions={SORT_OPTIONS}
          onSortChange={(v) => {
            setSortBy(v);
            setPage(1);
          }}
          savedViews={views}
          activeViewId={activeViewId}
          onViewChange={setActiveViewId}
          onSaveView={() => {
            const name = window.prompt("Name this view");
            if (name?.trim()) {
              saveView(name.trim(), { search, stage, tag, ownerFilter, segmentId, sortBy });
              toast("View saved", "success");
            }
          }}
          selectedCount={selectedIds.size}
          bulkActions={
            canManage ? (
              <Btn
                variant="ghost"
                className="text-xs text-status-red"
                loading={bulkDeleting}
                onClick={bulkDelete}
              >
                Delete selected
              </Btn>
            ) : undefined
          }
          className="mb-4"
        />

        {isError ? (
          <QueryError onRetry={() => refetch()} />
        ) : (
          <AsyncContent
            isLoading={isLoading}
            skeletonRows={6}
            isEmpty={isFirstRunContacts}
            empty={
              <ModuleEmptyState
                preset="contacts-empty"
                action={
                  canWrite ? (
                    <>
                      <Btn variant="primary" data-testid="add-contact-btn" onClick={() => setCreateOpen(true)}>
                        Add contact
                      </Btn>
                      <Btn variant="ghost" onClick={() => setImportOpen(true)}>
                        Import CSV
                      </Btn>
                    </>
                  ) : undefined
                }
              />
            }
          >
            <Table<Contact>
              data={data?.items ?? []}
              keyFn={(c) => c._id}
              stickyHeader
              emptyMessage="No contacts match your filters."
              emptyAction={
                <Btn variant="ghost" className="text-xs" onClick={() => { setSearch(""); setStage(""); setTag(""); setOwnerFilter(""); setSegmentId(""); setPage(1); }}>
                  Clear filters
                </Btn>
              }
              columns={[
                {
                  key: "select",
                  header: (
                    <input
                      type="checkbox"
                      aria-label="Select all on page"
                      checked={
                        !!data?.items.length &&
                        data.items.every((c) => selectedIds.has(c._id))
                      }
                      onChange={toggleSelectAll}
                      className="rounded border-border-hairline"
                    />
                  ),
                  render: (c) => (
                    <input
                      type="checkbox"
                      aria-label={`Select ${c.name}`}
                      checked={selectedIds.has(c._id)}
                      onChange={() => toggleSelect(c._id)}
                      className="rounded border-border-hairline"
                    />
                  ),
                },
                {
                  key: "name",
                  header: "Name",
                  render: (c) => (
                    <button
                      type="button"
                      onClick={() => contactDrawer.openRecord(c)}
                      className="font-medium text-text-primary hover:text-accent-cyan focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan rounded"
                    >
                      {c.name}
                    </button>
                  ),
                },
                {
                  key: "stage",
                  header: "Stage",
                  render: (c) => <LeadStageBadge stage={c.lifecycleStage} />,
                },
                {
                  key: "score",
                  header: "Score",
                  render: (c) => <ScoreBar score={c.score} />,
                },
                {
                  key: "source",
                  header: "Source",
                  render: (c) => (
                    <span className="text-text-muted">{c.source || "—"}</span>
                  ),
                },
                {
                  key: "tags",
                  header: "Tags",
                  render: (c) => (
                    <span className="text-xs text-text-muted">
                      {c.tags.slice(0, 2).join(", ")}
                      {c.tags.length > 2 ? ` +${c.tags.length - 2}` : ""}
                    </span>
                  ),
                },
                {
                  key: "last",
                  header: "Last activity",
                  render: (c) =>
                    c.lastActivityAt ? (
                      <span className="text-text-muted">
                        {formatShortDate(c.lastActivityAt)}
                      </span>
                    ) : (
                      "—"
                    ),
                },
              ]}
            />
            <Pagination
              page={page}
              pageSize={pageSize}
              total={data?.total ?? 0}
              onPageChange={setPage}
              className="mt-4"
            />
          </AsyncContent>
        )}
      </Panel>

      <ContactDrawer
        contact={contactDrawer.record}
        open={contactDrawer.open}
        onClose={contactDrawer.close}
        loading={contactDrawer.loading}
        listQueryKey={listQueryKey}
      />

      <CreateContactModal open={createOpen} onClose={() => setCreateOpen(false)} clientId={clientId} />
      <ImportMapperModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        clientId={clientId}
      />
      <DedupModal open={dedupOpen} onClose={() => setDedupOpen(false)} clientId={clientId} />
      <FieldBuilderModal open={fieldsOpen} onClose={() => setFieldsOpen(false)} clientId={clientId} />
    </div>
  );
}
