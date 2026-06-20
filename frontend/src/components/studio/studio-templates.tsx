"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import { Panel } from "@/components/ui/panel";
import { Btn } from "@/components/ui/btn";
import { EmptyState } from "@/components/ui/empty-state";
import { QueryError } from "@/components/ui/query-error";
import type { ContentKind } from "./studio-config";
import { CONTENT_TYPES } from "./studio-config";

type Template = {
  _id: string;
  name: string;
  kind: string;
  settings: Record<string, unknown>;
};

type Props = {
  clientId: string;
  onApply?: (settings: { kind?: ContentKind; topic?: string; platform?: string; context?: string }) => void;
};

export function StudioTemplates({ clientId, onApply }: Props) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [kind, setKind] = useState("social_caption");

  const templatesQ = useQuery({
    queryKey: ["studio-templates", clientId],
    queryFn: async () => {
      const { data } = await api.get<Template[]>("/studio/templates", { params: { clientId } });
      return data;
    },
    enabled: !!clientId,
  });

  const save = useMutation({
    mutationFn: async () => {
      await api.post("/studio/templates", {
        clientId,
        name,
        kind,
        settings: { kind, topic: "", platform: "ig", context: "" },
      });
    },
    onSuccess: () => {
      setName("");
      queryClient.invalidateQueries({ queryKey: ["studio-templates", clientId] });
      toast("Template saved", "success");
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <div className="space-y-4">
      <Panel title="Save template">
        <div className="flex flex-wrap gap-2 max-w-lg">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Template name"
            className="flex-1 min-w-[160px] rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
          />
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value)}
            className="rounded-card border border-border-hairline bg-navy-base/40 px-3 py-2 text-sm"
            aria-label="Content type"
          >
            {CONTENT_TYPES.map((k) => (
              <option key={k.id} value={k.id}>
                {k.label}
              </option>
            ))}
          </select>
          <Btn onClick={() => save.mutate()} disabled={!name.trim() || save.isPending}>
            Save
          </Btn>
        </div>
      </Panel>

      {templatesQ.isError ? (
        <QueryError onRetry={() => templatesQ.refetch()} />
      ) : !templatesQ.data?.length ? (
        <EmptyState title="No templates" description="Save presets for quick reuse in Create." />
      ) : (
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {templatesQ.data.map((t) => (
            <Panel key={t._id} className="p-3">
              <p className="font-medium text-sm">{t.name}</p>
              <p className="type-caption text-text-muted capitalize">{t.kind}</p>
              {onApply && (
                <Btn
                  variant="ghost"
                  size="sm"
                  className="mt-2"
                  onClick={() =>
                    onApply({
                      kind: (t.settings.kind as ContentKind) || (t.kind as ContentKind),
                      topic: String(t.settings.topic ?? ""),
                      platform: String(t.settings.platform ?? "ig"),
                      context: String(t.settings.context ?? ""),
                    })
                  }
                >
                  Apply to Create
                </Btn>
              )}
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
