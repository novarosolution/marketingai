import type { QueryClient, QueryKey } from "@tanstack/react-query";
import { getErrorMessage } from "@/contexts/toast-context";
import type { Paginated } from "@/lib/types";

type ToastFn = (message: string, type?: "error" | "success" | "info") => void;

/** Optimistic update helpers for paginated list mutations with rollback. */
export function optimisticListUpdate<T extends { _id: string }>({
  queryClient,
  queryKey,
  itemId,
  patch,
}: {
  queryClient: QueryClient;
  queryKey: QueryKey;
  itemId: string;
  patch: Partial<T>;
}) {
  const previous = queryClient.getQueryData<Paginated<T>>(queryKey);
  if (previous) {
    queryClient.setQueryData<Paginated<T>>(queryKey, {
      ...previous,
      items: previous.items.map((item) =>
        item._id === itemId ? { ...item, ...patch } : item
      ),
    });
  }
  return { previous };
}

export function rollbackListUpdate<T>(
  queryClient: QueryClient,
  queryKey: QueryKey,
  previous: Paginated<T> | undefined
) {
  if (previous) queryClient.setQueryData(queryKey, previous);
}

export function listMutationHandlers<T extends { _id: string }>({
  queryClient,
  queryKey,
  toast,
}: {
  queryClient: QueryClient;
  queryKey: QueryKey;
  toast: ToastFn;
}) {
  return {
    onError: (
      err: unknown,
      _vars: unknown,
      context: { previous?: Paginated<T> } | undefined
    ) => {
      rollbackListUpdate(queryClient, queryKey, context?.previous);
      toast(getErrorMessage(err), "error");
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey });
    },
  };
}
