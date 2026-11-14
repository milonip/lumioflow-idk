// /billing — reachable even when the trial has expired. Status, plans, history.
import { Wordmark } from "@/components/site/Site";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import { endSession } from "@/lib/session";
import { useBilling } from "@/lib/project";
import { errorFrom } from "@/lib/errors";
import type { BillingStatus } from "@/types";
import PlanCards, { inr } from "@/components/PlanCards";
import { BillingProfileForm, InvoiceList, SubscriptionSummary, rupees } from "@/components/BillingPanels";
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

  if (isLoading || !b) return <div className="p-8"><SkeletonBlock className="h-64" /></div>;
  const locked = !b.has_access;

  return (
    <div className="min-h-svh bg-[#FAF8F5]" data-testid="billing-page">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5">
        <Link to="/" aria-label="LumioFlow home"><Wordmark byline /></Link>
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

        <SectionCard title="Your subscription" testId="billing-status"><SubscriptionSummary /></SectionCard>

        <SectionCard title="Billing details" testId="billing-profile"><BillingProfileForm /></SectionCard>
        <p className="text-xs text-[#5C5862]" data-testid="billing-gst-note">{b.gst_note} Razorpay is in TEST MODE{b.razorpay_key_id?.startsWith("rzp_test_") ? "" : " — check configuration"}.</p>

        {!b.payments_configured ? (
          <p className="rounded-lg border border-[#F59E0B]/40 bg-[#FEF3C7] px-4 py-3 text-xs text-[#92400E]" data-testid="billing-not-configured">
            Online payments are not switched on yet. Plans are shown for reference. Contact <a className="font-semibold underline" href="mailto:support@lumioflow.io">support@lumioflow.io</a> if you need access restored.
          </p>
        ) : null}

        <PlanCards mode="billing" currentPlan={b.subscription_status === "active" ? b.plan_id : undefined} />

        <SectionCard title="Invoices & receipts" testId="billing-invoices"><InvoiceList /></SectionCard>

        <SectionCard title="Payment history" testId="billing-history">
          {b.payments.length === 0 ? <p className="text-xs text-[#8A8494]">No payments yet.</p> : (
            <table className="w-full text-left text-xs">
              <thead><tr className="border-b border-[#E8E4DD] text-[#8A8494]"><th className="py-2">Date</th><th>Plan</th><th>Amount</th><th>Status</th><th>Reference</th></tr></thead>
              <tbody>{b.payments.map((p) => (
                <tr key={p.id} className="border-b border-[#E8E4DD]/60"><td className="py-2">{formatDate(p.created_at)}</td><td>{p.plan_id}</td><td>{p.total_paise ? rupees(p.total_paise) : inr(p.amount_inr)}</td><td>{p.status}</td><td className="font-mono">{p.razorpay_payment_id ?? "—"}</td></tr>
              ))}</tbody>
            </table>
          )}
        </SectionCard>
      </main>
    </div>
  );
}
