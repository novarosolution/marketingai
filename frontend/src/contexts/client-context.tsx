"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/contexts/auth-context";
import type { Client, Paginated } from "@/lib/types";

const STORAGE_KEY = "novaro_client_id";

interface ClientContextValue {
  clients: Client[];
  client: Client | null;
  clientId: string | null;
  setClientId: (id: string) => void;
  loading: boolean;
}

const ClientContext = createContext<ClientContextValue | null>(null);

export function ClientProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [clientId, setClientIdState] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["clients", "all"],
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<Client>>("/clients", {
        params: { pageSize: 50 },
      });
      return res.items;
    },
    enabled: !!user,
  });

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) setClientIdState(stored);
  }, []);

  useEffect(() => {
    if (!clientId && data?.length) {
      const stored = localStorage.getItem(STORAGE_KEY);
      const pick = stored && data.find((c) => c._id === stored) ? stored : data[0]._id;
      setClientIdState(pick);
    }
  }, [data, clientId]);

  const setClientId = useCallback((id: string) => {
    setClientIdState(id);
    localStorage.setItem(STORAGE_KEY, id);
  }, []);

  const client = useMemo(
    () => data?.find((c) => c._id === clientId) ?? null,
    [data, clientId]
  );

  return (
    <ClientContext.Provider
      value={{
        clients: data ?? [],
        client,
        clientId,
        setClientId,
        loading: isLoading,
      }}
    >
      {children}
    </ClientContext.Provider>
  );
}

export function useClient() {
  const ctx = useContext(ClientContext);
  if (!ctx) throw new Error("useClient must be used within ClientProvider");
  return ctx;
}
