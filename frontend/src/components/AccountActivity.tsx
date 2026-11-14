// Settings → Login activity (active sessions, recent sign-ins, sign out others / everywhere)
// and the founder's own AI usage this month.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import { errorFrom } from "@/lib/errors";
import { queryClient as rootClient } from "@/lib/queryClient";
import type { AiUsage, LoginActivity as LoginActivityData } from "@/types";
import { SectionCard, SkeletonBlock } from "@/components/shared";
import { Button } from "@/components/ui/button";

function device(ua: string): string {
  if (!ua) return "Unknown device";
  const os = /iPhone|iPad/.test(ua) ? "iOS" : /Android/.test(ua) ? "Android" : /Mac OS X|Macintosh/.test(ua) ? "macOS" : /Windows/.test(ua) ? "Windows" : /Linux/.test(ua) ? "Linux" : "";
  const browser = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "";
  return [browser, os].filter(Boolean).join(" on ") || ua.slice(0, 40);
}

const when = (iso: string) => new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`).toLocaleString();

export function LoginActivity() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["login-activity"], queryFn: () => apiGet<LoginActivityData>("/auth/sessions") });
  const done = (m: { message: string }) => { toast.success(m.message); void qc.invalidateQueries({ queryKey: ["login-activity"] }); };
  const revoke = useMutation({ mutationFn: (id: string) => apiDelete<{ message: string }>(`/auth/sessions/${id}`), onSuccess: done, onError: (e) => toast.error(errorFrom(e)) });
  const others = useMutation({ mutationFn: () => apiPost<{ message: string }>("/auth/sessions/revoke-others"), onSuccess: done, onError: (e) => toast.error(errorFrom(e)) });
  const everywhere = useMutation({
    mutationFn: () => apiPost<{ message: string }>("/auth/logout-everywhere"),
    onSuccess: () => { rootClient.clear(); window.location.assign("/login"); },
    onError: (e) => toast.error(errorFrom(e)),
  });
  return (
    <SectionCard title="Login activity" testId="settings-login-activity" action={
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" disabled={others.isPending} onClick={() => others.mutate()} data-testid="sessions-revoke-others-button">Sign out other sessions</Button>
        <Button size="sm" variant="outline" disabled={everywhere.isPending} onClick={() => { if (window.confirm("Sign out of LumioFlow on every device, including this one?")) everywhere.mutate(); }} data-testid="sessions-logout-everywhere-button">Sign out everywhere</Button>
      </div>
    }>
      {!q.data ? <SkeletonBlock className="h-24" /> : (
        <div className="grid gap-5 text-sm lg:grid-cols-2">
          <div>
            <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#8A8494]">Active sessions ({q.data.sessions.length})</p>
            <ul className="flex flex-col gap-2" data-testid="sessions-list">
              {q.data.sessions.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-3 border border-[#E8E4DD] bg-white px-3 py-2" data-testid={`session-row-${s.id}`}>
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{device(s.user_agent)} {s.current ? <span className="ml-1 bg-[#E5FF00] px-1.5 py-0.5 text-[10px] font-bold uppercase">This device</span> : null}</span>
                    <span className="block text-xs text-[#5C5862]">{s.ip || "unknown IP"} · last active {when(s.last_seen_at)}</span>
                  </span>
                  {!s.current ? <Button size="sm" variant="ghost" disabled={revoke.isPending} onClick={() => revoke.mutate(s.id)} data-testid={`session-revoke-${s.id}`}>Sign out</Button> : null}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#8A8494]">Recent sign-ins</p>
            <ul className="flex flex-col gap-1.5" data-testid="signins-list">
              {q.data.recent_sign_ins.map((e) => (
                <li key={`${e.at}-${e.ip}`} className="text-xs text-[#5C5862]"><strong className="text-[#121214]">{when(e.at)}</strong> · {e.method === "register" ? "account created" : "signed in"} · {device(e.user_agent)} · {e.ip || "unknown IP"}</li>
              ))}
            </ul>
            <p className="mt-3 text-[11px] text-[#8A8494]">Don't recognise a sign-in? Sign out everywhere and reset your password.</p>
          </div>
        </div>
      )}
    </SectionCard>
  );
}

export function AiUsageCard() {
  const q = useQuery({ queryKey: ["ai-usage"], queryFn: () => apiGet<AiUsage>("/ai/usage") });
  const u = q.data;
  const pct = u ? Math.min(100, Math.round((u.month_tokens / Math.max(1, u.user_monthly_token_limit)) * 100)) : 0;
  return (
    <SectionCard title="Your AI usage" testId="settings-ai-usage">
      {!u ? <SkeletonBlock className="h-16" /> : (
        <div className="flex flex-col gap-3 text-sm">
          <p data-testid="ai-usage-month"><strong>{u.month_tokens.toLocaleString()}</strong> of {u.user_monthly_token_limit.toLocaleString()} AI tokens used this month ({pct}%).</p>
          <div className="h-2 bg-[#EEEAE3]"><div className="h-full bg-[#121214]" style={{ width: `${pct}%` }} /></div>
          {u.by_feature.length ? (
            <ul className="flex flex-wrap gap-2 text-xs" data-testid="ai-usage-features">
              {u.by_feature.map((r) => <li key={r.key} className="border border-[#E8E4DD] px-2 py-1">{r.key.replace("_", " ")}: {r.calls} request{r.calls === 1 ? "" : "s"}</li>)}
            </ul>
          ) : <p className="text-xs text-[#8A8494]">No AI requests in the last 30 days.</p>}
        </div>
      )}
    </SectionCard>
  );
}
