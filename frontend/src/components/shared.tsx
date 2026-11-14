// Small shared UI pieces used across pages.
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import Lumio from "@/components/Lumio";

export function PageHeader({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-2xl">
        <h1 className="text-2xl font-bold tracking-tight text-[#121214] sm:text-3xl">{title}</h1>
        {description ? <p className="mt-1 text-sm leading-relaxed text-[#5C5862]">{description}</p> : null}
      </div>
      {children ? <div className="flex shrink-0 items-center gap-2">{children}</div> : null}
    </div>
  );
}

export function EmptyState({
  mood = "heroPoint",
  title,
  message,
  children,
}: {
  mood?: "heroPoint" | "thinking" | "building" | "focused" | "shipping";
  title: string;
  message: string;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[#E8E4DD] bg-white/60 px-6 py-10 text-center">
      <Lumio mood={mood} size="md" />
      <p className="text-sm font-semibold text-[#121214]">{title}</p>
      <p className="max-w-md text-xs leading-relaxed text-[#8A8494]">{message}</p>
      {children ? <div className="mt-1">{children}</div> : null}
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  tone = "default",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "default" | "lime" | "purple" | "danger";
}) {
  const tones = {
    default: "bg-white text-[#121214]",
    lime: "bg-[#F5FCC2] text-[#3D4400] border-[#E5FF00]/60",
    purple: "bg-[#EDE8FF] text-[#3B22B8] border-[#6B4CFF]/30",
    danger: "bg-[#FEECEC] text-[#B42318] border-[#EF4444]/30",
  } as const;
  return (
    <div className={`rounded-xl border border-[#E8E4DD] p-4 shadow-[0_1px_3px_rgba(0,0,0,0.03)] ${tones[tone]}`}>
      <p className="text-xs font-semibold uppercase tracking-[0.08em] opacity-70">{label}</p>
      <p className="mt-1 text-xl font-bold tracking-tight">{value}</p>
      {hint ? <p className="mt-0.5 text-xs opacity-70">{hint}</p> : null}
    </div>
  );
}

export function AiModeBadge({ mode, provider }: { mode: string; provider?: string }) {
  const map: Record<string, [string, string]> = {
    connected: [`AI connected${provider ? ` · ${provider}` : ""}`, "border-[#6B4CFF]/25 bg-[#6B4CFF]/10 text-[#3B22B8]"],
    demo: ["Demo AI (dev)", "border-[#F59E0B]/40 bg-[#FEF3C7] text-[#92400E]"],
    configured_unverified: ["AI not yet verified", "border-[#F59E0B]/40 bg-[#FEF3C7] text-[#92400E]"],
    error: ["AI connection failing", "border-[#EF4444]/30 bg-[#FEECEC] text-[#B42318]"],
    not_configured: ["AI not connected", "border-[#E8E4DD] bg-[#F4F0EB] text-[#5C5862]"],
  };
  const [label, cls] = map[mode] ?? map.not_configured;
  return <Badge className={cls} data-testid="ai-mode-badge">{label}</Badge>;
}

export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = "Delete",
  onConfirm,
  busy,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  confirmLabel?: string;
  onConfirm: () => void;
  busy?: boolean;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" size="sm" onClick={() => onOpenChange(false)} data-testid="confirm-cancel-button">
            Cancel
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={onConfirm}
            disabled={busy}
            data-testid="confirm-delete-button"
          >
            {busy ? "Working…" : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function SkeletonBlock({ className = "" }: { className?: string }) {
  return <div className={`motion-safe:animate-pulse rounded-lg bg-[#EFEAE2] ${className}`} />;
}

/** Shown by every project-scoped page when the user has no projects left. */
export function NoProject() {
  return (
    <EmptyState
      mood="building"
      title="No active project"
      message="Every module works inside a project. Start one with the guided onboarding — Lumio will set up your workspace from your answers."
    >
      <a
        href="/onboarding?new=1"
        className="inline-flex items-center rounded-lg bg-[#121214] px-4 py-2 text-sm font-semibold text-white transition-colors duration-150 hover:bg-[#2A2930]"
        data-testid="no-project-start-button"
      >
        Start a project
      </a>
    </EmptyState>
  );
}

export function modelLabel(provider: string): string {
  if (provider.startsWith("claude-sonnet")) return "Claude Sonnet";
  if (provider.startsWith("claude-haiku")) return "Claude Haiku";
  if (provider === "openai_compatible" || provider === "emergent") return "your configured model";
  return provider;
}

export function ProviderNote({ provider }: { provider: string }) {
  if (provider === "demo") {
    return (
      <p className="flex items-start gap-2 rounded-lg border border-[#F59E0B]/40 bg-[#FEF3C7] px-3 py-2 text-xs leading-relaxed text-[#92400E]" data-testid="provider-note-demo">
        <strong className="shrink-0">Demo mode.</strong>
        This document was assembled from templates using your inputs — it is not model-generated and contains no
        verified research. Treat every point as a prompt to investigate.
      </p>
    );
  }
  return (
    <p className="rounded-lg border border-[#6B4CFF]/25 bg-[#EDE8FF] px-3 py-2 text-xs leading-relaxed text-[#3B22B8]" data-testid="provider-note-ai">
      <strong>AI-generated assumptions.</strong> Produced by {modelLabel(provider)} from your project context. Nothing
      here is verified research — confirm facts and figures with primary sources before acting.
    </p>
  );
}

export function SectionCard({
  title,
  action,
  children,
  className = "",
  testId,
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  testId?: string;
}) {
  return (
    <section
      data-testid={testId}
      className={`rounded-xl border border-[#E8E4DD] bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.03)] transition-colors hover:border-[#D5CFC5] sm:p-6 ${className}`}
    >
      {title || action ? (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title ? <h2 className="text-base font-semibold tracking-tight text-[#121214]">{title}</h2> : <span />}
          {action}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function formatMoney(value: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(value);
  } catch {
    return `${currency} ${value.toLocaleString()}`;
  }
}
