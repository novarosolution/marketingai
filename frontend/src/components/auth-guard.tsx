"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user && pathname !== "/login") {
      router.replace("/login");
    }
    if (!loading && user?.role === "client") {
      router.replace("/portal");
    }
  }, [user, loading, pathname, router]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep">
        <div className="glass-card px-8 py-6 text-text-secondary">Loading…</div>
      </div>
    );
  }

  if (!user || user.role === "client") {
    return null;
  }

  return <>{children}</>;
}
