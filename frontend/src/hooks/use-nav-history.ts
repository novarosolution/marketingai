"use client";

import { useCallback, useEffect, useState } from "react";
import { usePathname } from "next/navigation";

const STORAGE_KEY = "novaro_nav_stack";
const MAX = 12;

function readStack(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as string[]) : [];
  } catch {
    return [];
  }
}

function writeStack(stack: string[]) {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stack.slice(-MAX)));
  } catch {
    /* ignore */
  }
}

/** Tracks recent routes and exposes "back to where I was". */
export function useNavHistory() {
  const pathname = usePathname();
  const [previous, setPrevious] = useState<string | null>(null);

  useEffect(() => {
    const stack = readStack();
    const last = stack[stack.length - 1];
    if (last && last !== pathname) {
      setPrevious(last);
    } else if (stack.length >= 2 && stack[stack.length - 1] === pathname) {
      setPrevious(stack[stack.length - 2] ?? null);
    }

    if (last !== pathname) {
      const next = [...stack.filter((p) => p !== pathname), pathname];
      writeStack(next);
    }
  }, [pathname]);

  const goBackHref = previous && previous !== pathname ? previous : null;

  const labelFor = useCallback((href: string) => {
    const map: Record<string, string> = {
      "/": "Dashboard",
      "/strategist": "Strategist",
      "/contacts": "CRM",
      "/deals": "Pipeline",
      "/content": "Content",
      "/approvals": "Approvals",
      "/clients": "Clients",
    };
    return map[href] ?? "previous page";
  }, []);

  return { goBackHref, backLabel: goBackHref ? labelFor(goBackHref) : null };
}
