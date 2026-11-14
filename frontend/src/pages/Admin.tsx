// /admin — ADMIN_EMAILS only (enforced by the backend; the UI just hides the link).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPost } from "@/lib/api";
import { errorFrom } from "@/lib/errors";
import { useAiStatus } from "@/lib/project";
import { PageHeader, SectionCard, SkeletonBlock, StatCard, formatDate } from "@/components/shared";
import { Button } from "@/components/ui/button";
import type { AdminActionOut, AiUsage, IntegrationsOut } from "@/types";
import { TaxSettings } from "@/components/TaxSettings";

interface AdminUser { id: string; email: string; name: string; created_at: string; status: string; plan_id: string | null; trial_end_date: string | null }
interface AdminPayment { id: string; user_id: string; plan_id: string; amount_inr: number; status: string; created_at: string }

export default function Admin() {
  const queryClient = useQueryClient();
  const overview = useQuery({ queryKey: ["admin", "overview"], queryFn: () => apiGet<Record<string, number>>("/admin/overview") });
  const users = useQuery({ queryKey: ["admin", "users"], queryFn: () => apiGet<{ total: number; users: AdminUser[] }>("/admin/users") });
  const pays = useQuery({ queryKey: ["admin", "payments"], queryFn: () => apiGet<AdminPayment[]>("/admin/payments") });
  const ai = useAiStatus();
  const usage = useQuery({ queryKey: ["admin", "ai-usage"], queryFn: () => apiGet<AiUsage>("/admin/ai/usage") });
  const integ = useQuery({ queryKey: ["admin", "integrations"], queryFn: () => apiGet<IntegrationsOut>("/admin/integrations") });
  const onAction = (r: AdminActionOut) => {
    queryClient.invalidateQueries({ queryKey: ["admin"] });
    if (r.status === "sent" || r.status === "ok") toast.success(r.message);
    else toast.info(r.message);
  };
  const emailTest = useMutation({ mutationFn: () => apiPost<AdminActionOut>("/admin/email/test"), onSuccess: onAction, onError: (e) => toast.error(errorFrom(e)) });
  const syncPlans = useMutation({ mutationFn: () => apiPost<AdminActionOut>("/admin/razorpay/sync-plans"), onSuccess: onAction, onError: (e) => toast.error(errorFrom(e)) });
  const test = useMutation({
    mutationFn: () => apiPost("/admin/ai/test"),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["aiStatus"] }); toast.success("Connection test finished"); },
    onError: (e) => toast.error(errorFrom(e)),
  });

  if (overview.isError) return <p className="text-sm text-[#B42318]" data-testid="admin-forbidden">{errorFrom(overview.error)}</p>;
  const o = overview.data;
  return (
    <div className="flex flex-col gap-6" data-testid="admin-page">
      <PageHeader title="Admin console" description="Operational view of accounts, trials, subscriptions, payments and AI health." />
      {!o ? <SkeletonBlock className="h-24" /> : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="admin-metrics">
          <StatCard label="Users" value={o.users} />
          <StatCard label="Active trials" value={o.active_trials} tone="lime" />
          <StatCard label="Expired" value={o.expired} tone={o.expired ? "danger" : "default"} />
          <StatCard label="Active subscriptions" value={o.active_subscriptions} tone="purple" />
          <StatCard label="Payments paid" value={o.payments_paid} />
          <StatCard label="Payments failed" value={o.payments_failed} />
          <StatCard label="AI requests (7d)" value={o.ai_requests_7d} hint={`${o.ai_failures_7d} failed`} />
          <StatCard label="Emails not sent" value={o.emails_not_configured} hint="Email provider not configured" />
        </div>
      )}
      <TaxSettings />
      <SectionCard title="Integrations" testId="admin-integrations" action={
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => emailTest.mutate()} disabled={emailTest.isPending} data-testid="admin-email-test-button">{emailTest.isPending ? "Sending…" : "Send test email to me"}</Button>
          <Button size="sm" variant="outline" onClick={() => syncPlans.mutate()} disabled={syncPlans.isPending} data-testid="admin-razorpay-sync-button">{syncPlans.isPending ? "Creating…" : "Create Razorpay plans"}</Button>
        </div>
      }>
        {!integ.data ? <SkeletonBlock className="h-24" /> : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {integ.data.checks.map((c) => (
              <li key={c.key} className="flex items-start gap-2 border border-[#E8E4DD] bg-white p-3 text-xs" data-testid={`admin-integration-${c.key}`}>
                <span className={`mt-0.5 h-2.5 w-2.5 shrink-0 ${c.ok ? "bg-[#16A34A]" : "bg-[#F59E0B]"}`} aria-hidden="true" />
                <span><strong className="text-[#121214]">{c.label}</strong> · {c.ok ? "ready" : "awaiting setup"}<span className="block text-[#5C5862]">{c.detail}</span></span>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>
      <SectionCard title="AI usage & estimated cost (30 days)" testId="admin-ai-usage">
        {!usage.data ? <SkeletonBlock className="h-24" /> : (
          <div className="flex flex-col gap-4 text-xs">
            <p data-testid="admin-ai-usage-today">Today: <strong>${usage.data.today_cost_usd.toFixed(4)}</strong> of the ${usage.data.daily_budget_usd} daily budget · per-user allowance {usage.data.user_monthly_token_limit.toLocaleString()} tokens / month. Costs are estimates from published per-token prices.</p>
            <div className="grid gap-4 md:grid-cols-3">
              {([["By feature", usage.data.by_feature], ["By model", usage.data.by_model], ["By user", usage.data.by_user]] as const).map(([title, rows]) => (
                <div key={title}>
                  <p className="mb-1 font-bold uppercase tracking-wider text-[#8A8494]">{title}</p>
                  <table className="w-full" data-testid={`admin-ai-usage-${title.split(" ")[1]}`}>
                    <tbody>
                      {rows.map((r) => (
                        <tr key={r.key} className="border-b border-[#EEEAE3]">
                          <td className="max-w-[140px] truncate py-1 pr-2">{r.key}</td>
                          <td className="py-1 pr-2 text-right">{r.calls}×</td>
                          <td className="py-1 pr-2 text-right">{r.tokens.toLocaleString()} tok</td>
                          <td className="py-1 text-right">${r.est_cost_usd.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
          </div>
        )}
      </SectionCard>
      <SectionCard title="AI service" testId="admin-ai" action={<Button size="sm" onClick={() => test.mutate()} disabled={test.isPending} data-testid="admin-ai-test-button">{test.isPending ? "Testing…" : "Run connection test"}</Button>}>
        <p className="text-sm">Status: <strong data-testid="admin-ai-mode">{ai.data?.mode}</strong>{ai.data?.last_test_at ? ` · last tested ${formatDate(ai.data.last_test_at)}` : ""}</p>
        {ai.data?.setup_instructions ? <p className="mt-1 text-xs text-[#92400E]">{ai.data.setup_instructions}</p> : null}
        {ai.data?.last_test_results ? (
          <ul className="mt-2 text-xs">{Object.entries(ai.data.last_test_results).map(([k, r]) => (
            <li key={k}>{k}: {r.ok ? "OK" : "FAILED"} · {r.model}{r.latency_ms ? ` · ${r.latency_ms} ms` : ""}{r.error ? ` · ${r.error}` : ""}</li>
          ))}</ul>
        ) : null}
      </SectionCard>
      <SectionCard title={`Users (${users.data?.total ?? "…"})`} testId="admin-users">
        <div className="overflow-x-auto"><table className="w-full min-w-[36rem] text-left text-xs">
          <thead><tr className="border-b border-[#E8E4DD] text-[#8A8494]"><th className="py-2">Name</th><th>Email</th><th>Joined</th><th>Status</th><th>Trial ends</th></tr></thead>
          <tbody>{(users.data?.users ?? []).map((u) => (
            <tr key={u.id} className="border-b border-[#E8E4DD]/60"><td className="py-2">{u.name}</td><td>{u.email}</td><td>{formatDate(u.created_at)}</td><td>{u.status}</td><td>{formatDate(u.trial_end_date)}</td></tr>
          ))}</tbody>
        </table></div>
      </SectionCard>
      <SectionCard title="Payments" testId="admin-payments">
        {(pays.data ?? []).length === 0 ? <p className="text-xs text-[#8A8494]">No payment records.</p> : (
          <table className="w-full text-left text-xs"><tbody>{pays.data!.map((p) => (
            <tr key={p.id} className="border-b border-[#E8E4DD]/60"><td className="py-2">{formatDate(p.created_at)}</td><td>{p.plan_id}</td><td>₹{p.amount_inr}</td><td>{p.status}</td></tr>
          ))}</tbody></table>
        )}
      </SectionCard>
    </div>
  );
}
