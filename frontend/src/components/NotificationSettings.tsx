// Settings → Email notifications + Monday Founder Digest preview / send-to-self.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import { errorFrom } from "@/lib/errors";
import type { DigestOut, DigestSendOut, NotificationPrefs } from "@/types";
import { SectionCard, SkeletonBlock } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const ZONES = [
  "Asia/Kolkata", "Asia/Dubai", "Asia/Singapore", "Asia/Tokyo", "Australia/Sydney", "Europe/London", "Europe/Berlin",
  "Africa/Lagos", "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Sao_Paulo", "UTC",
];

export function NotificationSettings() {
  const queryClient = useQueryClient();
  const prefs = useQuery({ queryKey: ["prefs"], queryFn: () => apiGet<NotificationPrefs>("/auth/preferences") });
  const [draft, setDraft] = useState<NotificationPrefs | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  useEffect(() => { if (prefs.data) setDraft(prefs.data); }, [prefs.data]);

  const save = useMutation({
    mutationFn: (p: NotificationPrefs) => apiPut<NotificationPrefs>("/auth/preferences", p),
    onSuccess: (p) => { queryClient.setQueryData(["prefs"], p); toast.success("Email preferences saved"); },
    onError: (e) => toast.error(errorFrom(e)),
  });
  const sendTest = useMutation({
    mutationFn: () => apiPost<DigestSendOut>("/digest/send-test"),
    onSuccess: (r) => (r.status === "sent" ? toast.success(r.message) : toast.info(r.message)),
    onError: (e) => toast.error(errorFrom(e)),
  });
  const zones = draft && !ZONES.includes(draft.timezone) ? [draft.timezone, ...ZONES] : ZONES;
  const dirty = !!draft && !!prefs.data && JSON.stringify(draft) !== JSON.stringify(prefs.data);

  return (
    <SectionCard title="Email notifications" testId="settings-notifications">
      {!draft ? <SkeletonBlock className="h-24" /> : (
        <div className="flex flex-col gap-4 text-sm">
          <label className="flex items-start gap-3">
            <Checkbox checked={draft.weekly_digest} onCheckedChange={(v) => setDraft({ ...draft, weekly_digest: !!v })} data-testid="prefs-weekly-digest-checkbox" />
            <span><strong>Monday Founder Digest</strong><span className="block text-xs text-[#5C5862]">Every Monday at 9:00 AM in your timezone — tasks, goals, risks and next actions from your project.</span></span>
          </label>
          <label className="flex items-start gap-3">
            <Checkbox checked={draft.trial_reminders} onCheckedChange={(v) => setDraft({ ...draft, trial_reminders: !!v })} data-testid="prefs-trial-reminders-checkbox" />
            <span><strong>Trial reminders</strong><span className="block text-xs text-[#5C5862]">7, 3 and 1 day before your trial ends. Account, security and payment emails are always sent.</span></span>
          </label>
          <div className="flex flex-col gap-1.5">
            <Label>Your timezone</Label>
            <Select value={draft.timezone} onValueChange={(v) => setDraft({ ...draft, timezone: v })}>
              <SelectTrigger className="w-64" data-testid="prefs-timezone-select"><SelectValue>{(v) => String(v).replace("_", " ")}</SelectValue></SelectTrigger>
              <SelectContent>{zones.map((z) => <SelectItem key={z} value={z}>{z.replace("_", " ")}</SelectItem>)}</SelectContent>
            </Select>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={!dirty || save.isPending} onClick={() => save.mutate(draft)} data-testid="prefs-save-button">Save preferences</Button>
            <Button size="sm" variant="outline" onClick={() => setShowPreview((v) => !v)} data-testid="digest-preview-toggle">{showPreview ? "Hide digest preview" : "Preview this week's digest"}</Button>
            <Button size="sm" variant="outline" disabled={sendTest.isPending} onClick={() => sendTest.mutate()} data-testid="digest-send-test-button">{sendTest.isPending ? "Sending…" : "Email it to me now"}</Button>
          </div>
          {showPreview ? <DigestPreview /> : null}
        </div>
      )}
    </SectionCard>
  );
}

function List({ title, items, testId }: { title: string; items: string[]; testId: string }) {
  return (
    <div data-testid={testId}>
      <p className="text-[11px] font-bold uppercase tracking-wider text-[#8A8494]">{title}</p>
      {items.length === 0 ? <p className="mt-1 text-xs text-[#8A8494]">Nothing here this week.</p> : (
        <ul className="mt-1 flex flex-col gap-1">{items.map((t) => <li key={t} className="border-l-[3px] border-[#E5FF00] pl-2 text-xs">{t}</li>)}</ul>
      )}
    </div>
  );
}

function DigestPreview() {
  const q = useQuery({ queryKey: ["digest-preview"], queryFn: () => apiGet<DigestOut>("/digest/preview") });
  if (q.isLoading) return <SkeletonBlock className="h-40" />;
  if (q.isError || !q.data) return <p className="text-xs text-[#B42318]">{errorFrom(q.error)}</p>;
  const d = q.data;
  const task = (t: DigestOut["outstanding"][number]) => `${t.title}${t.due_date ? ` · due ${t.due_date}` : ""}${t.overdue ? " · OVERDUE" : ""}`;
  return (
    <div className="flex flex-col gap-3 border-2 border-[#0B0B0B] bg-white p-4" data-testid="digest-preview">
      <p className="text-sm"><strong>{d.project_name ?? "No project yet"}</strong>{d.stage ? ` · ${d.stage}` : ""} · {d.progress}% progress <span className="text-xs text-[#8A8494]">({d.week_key})</span></p>
      <p className="text-xs text-[#5C5862]" data-testid="digest-ai-insight">
        {d.ai_insight ? <><strong>Lumio's take (AI-generated):</strong> {d.ai_insight}</> : d.ai_status === "unavailable" ? "AI insight unavailable right now — the rest of the digest comes from your data." : "AI insights appear here once the LumioFlow AI service is connected. Everything else comes straight from your project data."}
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <List title="Outstanding tasks" items={d.outstanding.map(task)} testId="digest-outstanding" />
        <List title="Completed this week" items={d.completed.map((t) => t.title)} testId="digest-completed" />
        <List title="Goals" items={d.goals.map((g) => `${g.horizon}: ${g.done} done / ${g.active} active`)} testId="digest-goals" />
        <List title="Upcoming" items={[...d.upcoming.map(task), ...d.milestones.map((m) => `Milestone: ${m}`)]} testId="digest-upcoming" />
        <List title="Risks to watch" items={d.risks} testId="digest-risks" />
        <List title="Suggested next actions (from your data)" items={d.next_actions} testId="digest-next-actions" />
      </div>
    </div>
  );
}
