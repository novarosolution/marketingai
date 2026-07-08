"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Client, Paginated } from "@/lib/types";

export function useDefaultClient() {
  return useQuery({
    queryKey: ["clients", "default"],
    queryFn: async () => {
      const { data } = await api.get<Paginated<Client>>("/clients", {
        params: { pageSize: 1, status: "active" },
      });
      return data.items[0] ?? null;
    },
    staleTime: 5 * 60 * 1000,
  });
}
