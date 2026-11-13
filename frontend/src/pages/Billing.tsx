// /billing — reachable even when the trial has expired. Status, plans, history.
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import { endSession } from "@/lib/session";
import { useBilling } from "@/lib/project";
import { errorFrom } from "@/lib/errors";
import type { BillingStatus } from "@/types";
import PlanCards, { inr } from "@/components/PlanCards";
import Lumio from "@/components/Lumio";
import { ConfirmDialog, SectionCard, SkeletonBlock, formatDate } from "@/components/shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { useState } from "react";

const STATUS_COPY: Record<string, string> = {
  trialing: "Free trial",
  active: "Active",
  expired: "Trial ended",
  payment_pending: "Payment pending",
  cancelled: "Cancelled",
  suspended: "Suspended",
};

export default function Billing() {
  const { data: b, isLoading } = useBilling();
  const queryClient = useQueryClient();
  const [confirmCancel, setConfirmCancel] = useState(false);
  const cancel = useMutation({
    mutationFn: () => apiPost<BillingStatus>("/billing/cancel"),
    onSuccess: (s) => {
      queryClient.setQueryData(["billing"], s);
      setConfirmCancel(false);
      toast.success("Auto-renewal cancelled. Access continues until the end of the paid period.");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  if (isLoading || !b) return <div className="p-8"><SkeletonBlock className="h-64" /></div>;
  const locked = !b.has_access;

  return (
    <div className="min-h-svh bg-[#FAF8F5]" data-testid="billing-page">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5">
        <Link to="/" className="flex items-center gap-2"><img src="/lumio/lumio-hero-point.png" alt="" className="h-8 w-8 object-contain" /><span className="font-bold tracking-tight">LumioFlow</span></Link>
        <div className="flex gap-2">
          {!locked ? <Link to="/dashboard" className={buttonVariants({ variant: "outline", size: "sm" })} data-testid="billing-back-dashboard">Back to workspace</Link> : null}
          <Button variant="ghost" size="sm" onClick={() => void endSession()} data-testid="billing-logout">Log out</Button>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-5 pb-16 pt-4">
        {locked ? (
          <div className="flex items-center gap-4 rounded-xl border border-[#E8E4DD] bg-white p-5" data-testid="billing-expired-notice">
            <Lumio mood="focused" size="md" />
            <div>
              <h1 className="text-xl font-bold tracking-tight">{b.subscription_status === "payment_pending" ? "We're waiting for your payment" : "Your free trial has ended"}</h1>
              <p className="mt-1 text-sm text-[#5C5862]">All your projects, documents, financials and Business Brain records are safe. Choose a plan to pick up exactly where you left off.</p>
            </div>
          </div>
        ) : (
          <h1 className="text-2xl font-bold tracking-tight">Billing</h1>
        )}

        <SectionCard title="Your subscription" testId="billing-status">
          <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
            <dt className="text-[#8A8494]">Status</dt><dd data-testid="billing-status-value">{STATUS_COPY[b.subscription_status] ?? b.subscription_status}{b.cancel_at_period_end ? " · won't renew" : ""}</dd>
            <dt className="text-[#8A8494]">Plan</dt><dd>{b.plan_id === "trial" ? "30-day free trial" : b.plan_id.replace("_", " ")}</dd>
            {b.subscription_status === "trialing" ? (<><dt className="text-[#8A8494]">Trial ends</dt><dd data-testid="billing-trial-end">{formatDate(b.trial_end_date)} ({b.days_left} days left)</dd></>) : null}
            {b.subscription_end_date ? (<><dt className="text-[#8A8494]">Current period ends</dt><dd>{formatDate(b.subscription_end_date)}</dd></>) : null}
          </dl>
          {b.subscription_status === "active" && !b.cancel_at_period_end && b.payments.some((p) => p.kind === "recurring" && p.status === "paid") ? (
            <Button variant="outline" size="sm" className="mt-4" onClick={() => setConfirmCancel(true)} data-testid="billing-cancel-button">Cancel auto-renewal</Button>
          ) : null}
        </SectionCard>

        {!b.payments_configured ? (
          <p className="rounded-lg border border-[#F59E0B]/40 bg-[#FEF3C7] px-4 py-3 text-xs text-[#92400E]" data-testid="billing-not-configured">
            Online payments are not switched on yet. Plans are shown for reference. Contact <a className="font-semibold underline" href="mailto:notifications@lumioflow.io">notifications@lumioflow.io</a> if you need access restored.
          </p>
        ) : null}

        <PlanCards mode="billing" currentPlan={b.subscription_status === "active" ? b.plan_id : undefined} />

        <SectionCard title="Payment history" testId="billing-history">
          {b.payments.length === 0 ? <p className="text-xs text-[#8A8494]">No payments yet.</p> : (
            <table className="w-full text-left text-xs">
              <thead><tr className="border-b border-[#E8E4DD] text-[#8A8494]"><th className="py-2">Date</th><th>Plan</th><th>Amount</th><th>Status</th><th>Reference</th></tr></thead>
              <tbody>{b.payments.map((p) => (
                <tr key={p.id} className="border-b border-[#E8E4DD]/60"><td className="py-2">{formatDate(p.created_at)}</td><td>{p.plan_id}</td><td>{inr(p.amount_inr)}</td><td>{p.status}</td><td className="font-mono">{p.razorpay_payment_id ?? "—"}</td></tr>
              ))}</tbody>
            </table>
          )}
        </SectionCard>
      </main>
      <ConfirmDialog open={confirmCancel} onOpenChange={setConfirmCancel} title="Cancel auto-renewal?" description="You keep access until the current period ends. You won't be charged again." confirmLabel="Cancel renewal" onConfirm={() => cancel.mutate()} busy={cancel.isPending} />
    </div>
  );
}
