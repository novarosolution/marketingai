"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { StudioHistoryItem } from "@/lib/types";
import { Panel } from "@/components/ui/panel";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import { PanelSkeleton } from "@/components/ui/skeleton";
import { Btn } from "@/components/ui/btn";
import { useState } from "react";

type Props = {
  clientId: string;
  onReuse?: (item: StudioHistoryItem) => void;
};

export function StudioHistory({ clientId, onReuse }: Props) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["studio-history", clientId, q],
    queryFn: async () => {
      const { data: items } = await api.get<StudioHistoryItem[]>("/studio/history", {
        params: { clientId, q: q || undefined },
      });
      return items;
    },
    enabled: !!clientId,
  });

  const toggleFavorite = useMutation({
    mutationFn: async ({ id, favorite }: { id: string; favorite: boolean }) => {
      await api.post(`/studio/history/${id}/favorite`, null, { params: { favorite } });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["studio-history", clientId] });
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  if (isLoading) return <PanelSkeleton rows={6} />;

  if (isError) return <QueryError onRetry={() => refetch()} />;

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search history…"
          className="flex-1 rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
        />
        <Btn variant="ghost" size="sm" onClick={() => refetch()}>
          Refresh
        </Btn>
      </div>
      {!data?.length ? (
        <EmptyState title="No generations yet" description="Text and image creations are saved here automatically." />
      ) : (
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((item) => {
            const out = item.outputData as { output?: string; caption?: string; url?: string; imageProvider?: string };
            const preview = out.output || out.caption || item.contentType;
            return (
              <Panel key={item._id} className="p-3">
                <div className="flex items-start justify-between gap-2">
                  <span className="rounded-full bg-navy-deep px-2 py-0.5 text-[10px] capitalize text-text-muted">
                    {item.kind} · {item.contentType}
                  </span>
                  {item.favorite ? (
                    <button
                      type="button"
                      aria-label="Unfavorite"
                      onClick={() => toggleFavorite.mutate({ id: item._id, favorite: false })}
                    >
                      ★
                    </button>
                  ) : (
                    <button
                      type="button"
                      aria-label="Favorite"
                      className="text-text-muted"
                      onClick={() => toggleFavorite.mutate({ id: item._id, favorite: true })}
                    >
                      ☆
                    </button>
                  )}
                </div>
                {out.url && item.kind === "image" && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={out.url} alt="" className="mt-2 h-24 w-full rounded-card object-cover" />
                )}
                <p className="mt-2 line-clamp-3 text-xs text-text-secondary">{preview}</p>
                {out.imageProvider && (
                  <p className="mt-1 text-[10px] text-accent-cyan">{out.imageProvider}</p>
                )}
                {onReuse && item.kind === "text" && out.output && (
                  <Btn variant="ghost" size="sm" className="mt-2" onClick={() => onReuse(item)}>
                    Re-use
                  </Btn>
                )}
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
}
