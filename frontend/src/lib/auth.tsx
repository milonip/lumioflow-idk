// Auth hooks + route guards. Session state is the ["me"] react-query entry
// (GET /api/auth/me); the cookie itself is owned by the backend.
import { useQuery } from "@tanstack/react-query";
import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { apiGet } from "@/lib/api";
import type { BillingStatus, User } from "@/types";

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const user = await apiGet<User>("/auth/me");
      return user;
    },
    retry: false,
    staleTime: 60_000,
  });
}

export function Splash({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex min-h-svh flex-col items-center justify-center gap-4 bg-[#FAF8F5]">
      <img src="/lumio/lumio-thinking.png" alt="Lumio is thinking" className="h-20 w-20 object-contain motion-safe:animate-pulse" />
      <p className="text-sm text-[#8A8494]">{label}</p>
    </div>
  );
}

/** Blocks a subtree until auth is known; optional onboarding gate. */
export function RequireAuth({
  children,
  requireOnboarding = true,
  requireAccess = true,
}: {
  children: ReactNode;
  requireOnboarding?: boolean;
  requireAccess?: boolean;
}) {
  const { data: me, isLoading } = useMe();
  const location = useLocation();
  // Access is decided by the backend (GET /billing/status); every paid API enforces it again with 402.
  const billing = useQuery({
    queryKey: ["billing"],
    queryFn: () => apiGet<BillingStatus>("/billing/status"),
    enabled: !!me,
    staleTime: 60_000,
    refetchOnWindowFocus: true,
  });
  if (isLoading || (me && billing.isLoading)) return <Splash label="Checking your session…" />;
  if (!me) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (requireAccess && billing.data && !billing.data.has_access) return <Navigate to="/billing" replace />;
  if (requireOnboarding && !me.onboarding_completed && location.pathname !== "/onboarding") {
    return <Navigate to="/onboarding" replace />;
  }
  return <>{children}</>;
}
