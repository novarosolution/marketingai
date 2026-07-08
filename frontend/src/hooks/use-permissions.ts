"use client";

import { useAuth } from "@/contexts/auth-context";

export type AppRole = "founder" | "manager" | "member" | "client";

const ROLE_RANK: Record<AppRole, number> = {
  client: -1,
  member: 0,
  manager: 1,
  founder: 2,
};

function rank(role: AppRole | undefined): number {
  if (!role) return -1;
  return ROLE_RANK[role] ?? -1;
}

/** Mirrors backend require_role() — founder > manager > member. */
export function usePermissions() {
  const { user } = useAuth();
  const role = (user?.role ?? "member") as AppRole;
  const r = rank(role);

  return {
    role,
    user,
    /** member+ — create / update records */
    canWrite: r >= ROLE_RANK.member,
    /** manager+ — delete, publish, integrations, spend approval */
    canManage: r >= ROLE_RANK.manager,
    /** founder — billing, team RBAC, API keys */
    canAdmin: r >= ROLE_RANK.founder,
    canDelete: r >= ROLE_RANK.manager,
    canPublish: r >= ROLE_RANK.manager,
    canSpend: r >= ROLE_RANK.manager,
    /** All sends require explicit confirm in UI regardless of role */
    canSend: r >= ROLE_RANK.member,
    atLeast: (minimum: "member" | "manager" | "founder") =>
      r >= ROLE_RANK[minimum],
  };
}
