// Billing building blocks shared by Settings → Billing and the /billing page:
// subscription summary + Cancel Subscription, billing details (GSTIN optional), invoices.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import { errorFrom } from "@/lib/errors";
import { useBilling } from "@/lib/project";
import type { BillingProfile, BillingStatus, InvoiceRecord } from "@/types";
import { ConfirmDialog, SectionCard, SkeletonBlock, formatDate } from "@/components/shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export const rupees = (paise: number) => `₹${(paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const STATUS: Record<string, string> = {
  trialing: "Free trial", active: "Active", expired: "Trial ended", payment_pending: "Payment pending", cancelled: "Cancelled",
};
const RENEWAL: Record<BillingStatus["renewal"], string> = {
  auto_renew: "Renews automatically (authorised Razorpay mandate)",
  cancelled: "Cancelled — won't renew",
  manual: "No automatic charge — you choose a plan when you're ready",
  none: "No renewal",
};

const STATES: [string, string][] = [
  ["01", "Jammu and Kashmir"], ["02", "Himachal Pradesh"], ["03", "Punjab"], ["04", "Chandigarh"], ["05", "Uttarakhand"],
  ["06", "Haryana"], ["07", "Delhi"], ["08", "Rajasthan"], ["09", "Uttar Pradesh"], ["10", "Bihar"], ["11", "Sikkim"],
  ["12", "Arunachal Pradesh"], ["13", "Nagaland"], ["14", "Manipur"], ["15", "Mizoram"], ["16", "Tripura"], ["17", "Meghalaya"],
  ["18", "Assam"], ["19", "West Bengal"], ["20", "Jharkhand"], ["21", "Odisha"], ["22", "Chhattisgarh"], ["23", "Madhya Pradesh"],
  ["24", "Gujarat"], ["26", "Dadra and Nagar Haveli and Daman and Diu"], ["27", "Maharashtra"], ["29", "Karnataka"], ["30", "Goa"],
  ["31", "Lakshadweep"], ["32", "Kerala"], ["33", "Tamil Nadu"], ["34", "Puducherry"], ["35", "Andaman and Nicobar Islands"],
  ["36", "Telangana"], ["37", "Andhra Pradesh"], ["38", "Ladakh"], ["97", "Other Territory"],
];

export function SubscriptionSummary({ showManageLink = false }: { showManageLink?: boolean }) {
  const { data: b } = useBilling();
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const cancel = useMutation({
    mutationFn: () => apiPost<BillingStatus>("/billing/cancel"),
    onSuccess: (s) => {
      qc.setQueryData(["billing"], s);
      setConfirm(false);
      toast.success(s.subscription_status === "trialing" ? "Your trial won't convert to a paid plan." : "Subscription cancelled — no further payments will be taken.");
    },
    onError: (e) => { setConfirm(false); toast.error(errorFrom(e)); },
  });
  if (!b) return <SkeletonBlock className="h-32" />;
  const trial = b.subscription_status === "trialing";
  const canCancel = (trial && !b.trial_cancelled) || b.renewal === "auto_renew";
  return (
    <div className="flex flex-col gap-4" data-testid="subscription-summary">
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[12rem_1fr]">
        <dt className="text-[#8A8494]">Current plan</dt><dd data-testid="sub-plan">{trial ? "30-day free trial (full access, ₹0)" : b.plan_name ?? b.plan_id}</dd>
        <dt className="text-[#8A8494]">Status</dt><dd data-testid="sub-status">{STATUS[b.subscription_status] ?? b.subscription_status}{b.trial_cancelled ? " · won't convert" : ""}</dd>
        {trial ? (<>
          <dt className="text-[#8A8494]">Trial started</dt><dd data-testid="sub-trial-start">{formatDate(b.trial_start_date)}</dd>
          <dt className="text-[#8A8494]">Trial ends</dt><dd data-testid="sub-trial-end">{formatDate(b.trial_end_date)} ({b.days_left} days left)</dd>
          <dt className="text-[#8A8494]">After the trial</dt><dd className="text-xs" data-testid="sub-upcoming-price">Starter ₹1,999/mo · Pro ₹3,999/mo · Founder+ ₹29,999/mo · Startup Foundation ₹19,999 one-time{b.gst_note.startsWith("GST") ? " (+ GST)" : ""}. Nothing is charged unless you choose a plan.</dd>
        </>) : null}
        {b.access_until && !trial ? (<><dt className="text-[#8A8494]">{b.renewal === "auto_renew" ? "Current period ends" : "Access until"}</dt><dd data-testid="sub-access-until">{formatDate(b.access_until)}</dd></>) : null}
        <dt className="text-[#8A8494]">Next billing date</dt><dd data-testid="sub-next-date">{b.next_billing_date ? formatDate(b.next_billing_date) : "—"}</dd>
        <dt className="text-[#8A8494]">Next payment</dt><dd data-testid="sub-next-amount">{b.next_payment_paise ? rupees(b.next_payment_paise) : "—"}</dd>
        <dt className="text-[#8A8494]">Renewal</dt><dd data-testid="sub-renewal">{RENEWAL[b.renewal]}</dd>
      </dl>
      <div className="flex flex-wrap gap-2">
        {canCancel ? <Button variant="outline" size="sm" onClick={() => setConfirm(true)} data-testid="cancel-subscription-button">Cancel subscription</Button> : null}
        {showManageLink ? <Link to="/billing" className={buttonVariants({ size: "sm" })} data-testid="settings-manage-billing-link">Plans & billing details</Link> : null}
      </div>
      <ConfirmDialog open={confirm} onOpenChange={setConfirm}
        title={trial ? "Cancel before the trial converts?" : "Cancel your subscription?"}
        description={trial ? "Nothing is charged during or after your trial unless you choose a plan. Cancelling records that you don't want a paid plan. You keep full access until the trial ends and all your data is kept."
          : `Automatic payments stop immediately. You keep access until ${b.access_until ? formatDate(b.access_until) : "the end of the paid period"}. Your account and data are kept.`}
        confirmLabel="Yes, cancel" onConfirm={() => cancel.mutate()} busy={cancel.isPending} />
    </div>
  );
}

export function InvoiceList() {
  const q = useQuery({ queryKey: ["invoices"], queryFn: () => apiGet<InvoiceRecord[]>("/billing/invoices") });
  if (!q.data) return <SkeletonBlock className="h-16" />;
  if (!q.data.length) return <p className="text-xs text-[#8A8494]" data-testid="invoices-empty">No invoices yet. They appear here automatically after each verified payment.</p>;
  const label = { invoice: "Tax invoice", receipt: "Payment receipt", credit_note: "Credit note" } as const;
  return (
    <table className="w-full text-left text-xs" data-testid="invoices-table">
      <thead><tr className="border-b border-[#E8E4DD] text-[#8A8494]"><th className="py-2">Number</th><th>Date</th><th>Type</th><th>Total</th><th /></tr></thead>
      <tbody>
        {q.data.map((i) => (
          <tr key={i.id} className="border-b border-[#E8E4DD]/60" data-testid={`invoice-row-${i.id}`}>
            <td className="py-2 font-mono">{i.number}</td>
            <td>{formatDate(i.issued_at)}</td>
            <td>{label[i.type]}{i.mode === "test" ? " · TEST" : ""}</td>
            <td>{rupees(i.total_paise)}</td>
            <td className="text-right"><a href={`/api/billing/invoices/${i.id}/pdf`} className="font-semibold underline" data-testid={`invoice-download-${i.id}`}>Download PDF</a></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const EMPTY: BillingProfile = { name: "", company_name: "", address: "", city: "", pin: "", state_code: "", gstin: "" };

export function BillingProfileForm() {
  const qc = useQueryClient();
  const { data: b } = useBilling();
  const [f, setF] = useState<BillingProfile>(EMPTY);
  useEffect(() => { if (b?.billing_profile) setF(b.billing_profile); }, [b?.billing_profile]);
  const save = useMutation({
    mutationFn: (p: BillingProfile) => apiPut<BillingProfile>("/billing/profile", p),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["billing"] }); toast.success("Billing details saved"); },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const set = (k: keyof BillingProfile) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const field = (k: keyof BillingProfile, label: string, ph = "") => (
    <div className="flex flex-col gap-1.5"><Label htmlFor={`bp-${k}`}>{label}</Label>
      <Input id={`bp-${k}`} value={f[k]} onChange={set(k)} placeholder={ph} data-testid={`billing-profile-${k}`} /></div>
  );
  return (
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate({ ...f, gstin: f.gstin.trim().toUpperCase() }); }} data-testid="billing-profile-form">
      {field("name", "Full name")}
      {field("company_name", "Business name (optional)")}
      <div className="sm:col-span-2">{field("address", "Billing address", "Building, street, area")}</div>
      {field("city", "City")}
      {field("pin", "PIN code", "6 digits")}
      <div className="flex flex-col gap-1.5"><Label>State</Label>
        <Select value={f.state_code} onValueChange={(v) => setF({ ...f, state_code: v })}>
          <SelectTrigger data-testid="billing-profile-state"><SelectValue placeholder="Choose state">{(v) => STATES.find(([c]) => c === v)?.[1] ?? "Choose state"}</SelectValue></SelectTrigger>
          <SelectContent>{STATES.map(([c, n]) => <SelectItem key={c} value={c}>{n}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      {field("gstin", "GSTIN (optional — for a B2B tax invoice)", "e.g. 27ABCDE1234F1Z5")}
      <div className="flex items-center gap-3 sm:col-span-2">
        <Button type="submit" size="sm" disabled={save.isPending} data-testid="billing-profile-save">{save.isPending ? "Saving…" : "Save billing details"}</Button>
        <span className="text-xs text-[#8A8494]">Needed before paying. Your invoice uses these details and your state determines the GST type.</span>
      </div>
    </form>
  );
}

export function SettingsBillingCard() {
  return (
    <div id="billing" className="flex flex-col gap-6">
      <SectionCard title="Billing" testId="settings-billing"><SubscriptionSummary showManageLink /></SectionCard>
      <SectionCard title="Invoices & receipts" testId="settings-invoices"><InvoiceList /></SectionCard>
    </div>
  );
}
