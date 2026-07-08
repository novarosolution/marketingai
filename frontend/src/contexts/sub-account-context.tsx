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
import type { Paginated, SubAccount } from "@/lib/types";

const STORAGE_KEY = "novaro_sub_account_id";

interface SubAccountContextValue {
  subAccounts: SubAccount[];
  subAccount: SubAccount | null;
  subAccountId: string | null;
  setSubAccountId: (id: string) => void;
  loading: boolean;
}

const SubAccountContext = createContext<SubAccountContextValue | null>(null);

export function SubAccountProvider({ children }: { children: React.ReactNode }) {
  const { user, isClientUser } = useAuth();
  const [subAccountId, setSubAccountIdState] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["sub-accounts"],
    queryFn: async () => {
      const { data: res } = await api.get<Paginated<SubAccount>>("/sub-accounts", {
        params: { pageSize: 50 },
      });
      return res.items;
    },
    enabled: !!user && !isClientUser,
  });

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) setSubAccountIdState(stored);
  }, []);

  useEffect(() => {
    if (!subAccountId && data?.length) {
      const stored = localStorage.getItem(STORAGE_KEY);
      const pick =
        stored && data.find((s) => s._id === stored) ? stored : data[0]._id;
      setSubAccountIdState(pick);
    }
  }, [data, subAccountId]);

  const setSubAccountId = useCallback((id: string) => {
    setSubAccountIdState(id);
    localStorage.setItem(STORAGE_KEY, id);
  }, []);

  const subAccount = useMemo(
    () => data?.find((s) => s._id === subAccountId) ?? null,
    [data, subAccountId]
  );

  return (
    <SubAccountContext.Provider
      value={{
        subAccounts: data ?? [],
        subAccount,
        subAccountId,
        setSubAccountId,
        loading: isLoading,
      }}
    >
      {children}
    </SubAccountContext.Provider>
  );
}

export function useSubAccount() {
  const ctx = useContext(SubAccountContext);
  if (!ctx) throw new Error("useSubAccount must be used within SubAccountProvider");
  return ctx;
}
