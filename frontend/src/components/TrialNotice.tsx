// Trial / subscription indicator. Chip = always-on topbar status; banner = only at
// the 7/3/1-day thresholds, dismissible per threshold (UI preference only — the
// backend alone decides access).
import { useState } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import type { BillingStatus } from "@/types";

function threshold(days: number | null): number | null {
  if (days === null) return null;
  return [1, 3, 7].find((t) => days <= t) ?? null;
}

export default function TrialNotice({ billing, variant }: { billing: BillingStatus; variant: "chip" | "banner" }) {
  const t = billing.subscription_status === "trialing" ? threshold(billing.days_left) : null;
  const key = `lumioflow.trialBannerDismissed.${t}`;
  const [dismissed, setDismissed] = useState(() => sessionStorage.getItem(key) === "1");

  if (variant === "chip") {
    if (billing.subscription_status === "trialing") {
      return (
        <Link
          to="/billing"
          className={`hidden rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors duration-150 md:inline-flex ${
            t ? "border-[#F59E0B]/40 bg-[#FEF3C7] text-[#92400E]" : "border-[#E5FF00]/60 bg-[#F5FCC2] text-[#3D4400] hover:bg-[#EEF9A8]"
          }`}
          data-testid="trial-chip"
        >
          Free trial · {billing.days_left} {billing.days_left === 1 ? "day" : "days"} left
        </Link>
      );
    }
    if (billing.subscription_status === "active") {
      return (
        <Link to="/billing" className="hidden rounded-full border border-[#6B4CFF]/25 bg-[#EDE8FF] px-2.5 py-0.5 text-xs font-medium text-[#3B22B8] md:inline-flex" data-testid="plan-chip">
          {billing.plan_id.replace("_", " ")} plan
        </Link>
      );
    }
    return null;
  }

  if (!t || dismissed) return null;
  return (
    <div className="mb-6 flex items-center gap-3 rounded-xl border border-[#F59E0B]/40 bg-[#FEF3C7] px-4 py-3 text-sm text-[#92400E]" data-testid="trial-banner">
      <span className="flex-1">
        Your free trial ends in <strong>{billing.days_left} {billing.days_left === 1 ? "day" : "days"}</strong>. Your work is safe either way —{" "}
        <Link to="/billing" className="font-semibold underline" data-testid="trial-banner-plans-link">choose a plan</Link> whenever you're ready.
      </span>
      <button
        onClick={() => {
          sessionStorage.setItem(key, "1");
          setDismissed(true);
        }}
        aria-label="Dismiss"
        className="rounded p-1 transition-colors duration-150 hover:bg-[#F59E0B]/15"
        data-testid="trial-banner-dismiss"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}
