// Admin → Tax & invoicing: supplier particulars, SAC code, GST rate and the verification switch
// that enables LIVE GST Tax Invoices. Nothing is pre-filled except what the owner supplied.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPut } from "@/lib/api";
import { errorFrom } from "@/lib/errors";
import type { TaxConfig } from "@/types";
import { SectionCard, SkeletonBlock } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function TaxSettings() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "tax"], queryFn: () => apiGet<TaxConfig>("/admin/tax") });
  const [f, setF] = useState<TaxConfig | null>(null);
  useEffect(() => { if (q.data) setF(q.data); }, [q.data]);
  const save = useMutation({
    mutationFn: (c: TaxConfig) => apiPut<TaxConfig>("/admin/tax", c),
    onSuccess: (c) => { qc.setQueryData(["admin", "tax"], c); toast.success(c.verified ? "Tax configuration verified — live GST invoices enabled" : "Tax configuration saved (not verified)"); },
    onError: (e) => toast.error(errorFrom(e)),
  });
  if (!f) return <SkeletonBlock className="h-40" />;
  const text = (k: keyof TaxConfig, label: string, ph = "") => (
    <div className="flex flex-col gap-1.5"><Label htmlFor={`tax-${k}`}>{label}</Label>
      <Input id={`tax-${k}`} value={String(f[k] ?? "")} placeholder={ph} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`tax-${k}`} /></div>
  );
  return (
    <SectionCard title="Tax & invoicing (GST)" testId="admin-tax">
      <form className="grid gap-3 text-sm sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate({ ...f, gst_rate: f.gst_rate === null || String(f.gst_rate) === "" ? null : Number(f.gst_rate) }); }}>
        {text("supplier_legal_name", "Legal name")}
        {text("supplier_trade_name", "Trade name")}
        <div className="sm:col-span-2">{text("supplier_address", "Registered address")}</div>
        {text("supplier_gstin", "GSTIN")}
        {text("supplier_state_code", "State code", "24")}
        {text("sac_code", "SAC code (verify with your CA)", "6 digits")}
        {text("gst_rate", "GST rate % (verify with your CA)", "e.g. 18")}
        <label className="flex items-center gap-2 sm:col-span-2">
          <Checkbox checked={f.prices_exclusive_of_gst} onCheckedChange={(v) => setF({ ...f, prices_exclusive_of_gst: !!v })} data-testid="tax-exclusive" />
          Listed prices exclude GST (GST is added on top at checkout)
        </label>
        <label className="flex items-start gap-2 sm:col-span-2">
          <Checkbox checked={f.verified} onCheckedChange={(v) => setF({ ...f, verified: !!v })} data-testid="tax-verified" />
          <span>Verified by our CA — enable <strong>live</strong> GST Tax Invoices. Until verified, live payments receive a payment receipt and no GST is charged. Test-mode payments use the separate TEST sequence.</span>
        </label>
        {f.verified_at ? <p className="text-xs text-[#5C5862] sm:col-span-2">Verified by {f.verified_by} on {new Date(f.verified_at).toLocaleString()}</p> : null}
        <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={save.isPending} data-testid="tax-save">Save tax configuration</Button></div>
      </form>
    </SectionCard>
  );
}
