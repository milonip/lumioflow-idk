// Stage-branching onboarding. Step 0 picks the stage; each stage has its own
// question set; final step names the project. Back/forward supported; the draft
// survives refresh (sessionStorage) and everything is saved server-side on finish.
// Edit mode: /onboarding?project=<id> prefills from saved answers.
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { setActiveProjectId } from "@/lib/project";
import type { OnboardingOut, Project, Stage, User } from "@/types";
import Lumio from "@/components/Lumio";
import type { LumioMood } from "@/components/Lumio";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { errorFrom } from "@/pages/Login";

interface StageDef {
  id: Stage;
  letter: string;
  title: string;
  blurb: string;
  questions: string[];
}

export const STAGES: StageDef[] = [
  {
    id: "exploring_idea",
    letter: "A",
    title: "Exploring an idea",
    blurb: "You have a problem or idea in mind and want to see if it's worth pursuing.",
    questions: [
      "What problem are you interested in solving?",
      "Who might experience this problem?",
      "Do you have a specific solution in mind?",
      "What interests you about this opportunity?",
    ],
  },
  {
    id: "building_startup",
    letter: "B",
    title: "Building a startup",
    blurb: "You're actively building — maybe a prototype, early users, or a team.",
    questions: [
      "What is your startup idea?",
      "Who is your target customer?",
      "What progress have you made?",
      "What is your biggest challenge right now?",
    ],
  },
  {
    id: "running_business",
    letter: "C",
    title: "Already running a business",
    blurb: "You have customers and revenue, and want to grow or operate better.",
    questions: [
      "What does your business do?",
      "Who are your customers?",
      "How does your business currently make money?",
      "What is your biggest operational or growth challenge?",
    ],
  },
  {
    id: "exploring_entrepreneurship",
    letter: "D",
    title: "Just exploring entrepreneurship",
    blurb: "No specific idea yet — you're curious about starting something.",
    questions: [
      "Which industries interest you?",
      "What skills or experience do you have?",
      "Are you interested in starting a business soon?",
      "What would you like help understanding?",
    ],
  },
];

const DRAFT_KEY = "lumioflow.onboardingDraft";
const STEP_MOODS: LumioMood[] = ["waving", "thinking", "focused", "building", "excited", "celebrating"];

interface Draft {
  stage: Stage | null;
  answers: Record<string, string>;
  projectName: string;
  step: number;
}

const EMPTY: Draft = { stage: null, answers: {}, projectName: "", step: 0 };

function loadDraft(): Draft {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    return raw ? { ...EMPTY, ...(JSON.parse(raw) as Draft) } : EMPTY;
  } catch {
    return EMPTY;
  }
}

export default function Onboarding() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params] = useSearchParams();
  const editProjectId = params.get("project");
  const isNewProject = params.get("new") === "1";
  const { data: me } = useMe();
  const [draft, setDraft] = useState<Draft>(() => (editProjectId || isNewProject ? EMPTY : loadDraft()));
  const [error, setError] = useState<string | null>(null);

  // Edit mode: prefill from saved answers + project.
  const existing = useQuery({
    queryKey: ["onboarding", editProjectId],
    queryFn: () => apiGet<OnboardingOut>(`/onboarding/${editProjectId}`),
    enabled: !!editProjectId,
    retry: false,
  });
  const existingProject = useQuery({
    queryKey: ["project", editProjectId],
    queryFn: () => apiGet<Project>(`/projects/${editProjectId}`),
    enabled: !!editProjectId,
    retry: false,
  });
  useEffect(() => {
    if (existing.data && existingProject.data) {
      const answers: Record<string, string> = {};
      existing.data.answers.forEach((a) => (answers[a.question] = a.answer));
      setDraft({ stage: existing.data.stage, answers, projectName: existingProject.data.name, step: 1 });
    }
  }, [existing.data, existingProject.data]);

  // Persist the draft (new-user flow only) so a refresh never loses answers.
  useEffect(() => {
    if (!editProjectId) sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
  }, [draft, editProjectId]);

  const stageDef = useMemo(() => STAGES.find((s) => s.id === draft.stage) ?? null, [draft.stage]);
  const questions = stageDef?.questions ?? [];
  // Steps: 0 = stage; 1..n = questions; n+1 = project name.
  const totalSteps = questions.length + 2;
  const step = draft.step;
  const isQuestion = step >= 1 && step <= questions.length;
  const isName = stageDef !== null && step === questions.length + 1;
  const currentQuestion = isQuestion ? questions[step - 1] : null;
  const currentAnswer = currentQuestion ? draft.answers[currentQuestion] ?? "" : "";

  const complete = useMutation({
    mutationFn: () =>
      apiPost<Project>("/onboarding/complete", {
        stage: draft.stage,
        project_name: draft.projectName.trim(),
        answers: questions
          .filter((q) => (draft.answers[q] ?? "").trim())
          .map((q) => ({ question: q, answer: draft.answers[q].trim() })),
        project_id: editProjectId ?? undefined,
      }),
    onSuccess: (project) => {
      sessionStorage.removeItem(DRAFT_KEY);
      setActiveProjectId(project.id);
      // Update the session cache first so the dashboard guard doesn't bounce us back here.
      queryClient.setQueryData<User>(["me"], (old) => (old ? { ...old, onboarding_completed: true } : old));
      queryClient.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "me" });
      toast.success(editProjectId ? "Project profile updated" : `Workspace ready — welcome to ${project.name}`);
      navigate("/dashboard", { replace: true });
    },
    onError: (e) => setError(errorFrom(e)),
  });

  const go = (next: number) => {
    setError(null);
    setDraft((d) => ({ ...d, step: next }));
  };

  const canAdvance = () => {
    if (step === 0) return draft.stage !== null;
    if (isQuestion) return currentAnswer.trim().length >= 2;
    if (isName) return draft.projectName.trim().length >= 1;
    return false;
  };

  const advance = () => {
    if (!canAdvance()) {
      setError(isQuestion ? "Write at least a few words — rough is fine, you can edit later." : isName ? "Give your project a working name." : "Pick the stage that fits best.");
      return;
    }
    if (isName) {
      complete.mutate();
      return;
    }
    go(step + 1);
  };

  const mood = STEP_MOODS[Math.min(step, STEP_MOODS.length - 1)];
  const progressPct = stageDef ? Math.round((step / (totalSteps - 1)) * 100) : 0;

  return (
    <div className="min-h-svh bg-[#FAF8F5]" data-testid="onboarding-page">
      <header className="mx-auto flex h-16 w-full max-w-5xl items-center justify-between px-5">
        <div className="flex items-center gap-2">
          <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-8 w-8 object-contain" />
          <span className="text-base font-bold tracking-tight text-[#121214]">LumioFlow</span>
        </div>
        {editProjectId || me?.onboarding_completed ? (
          <Button variant="ghost" size="sm" onClick={() => navigate("/dashboard")} data-testid="onboarding-exit-button">
            Back to dashboard
          </Button>
        ) : (
          <span className="text-xs text-[#8A8494]">Hi {me?.name?.split(" ")[0] ?? "founder"} 👋</span>
        )}
      </header>

      {/* Progress bar */}
      <div className="mx-auto w-full max-w-5xl px-5">
        <div className="h-1 w-full overflow-hidden rounded-full bg-[#E8E4DD]">
          <div
            className="h-full rounded-full bg-[#121214] transition-[width] duration-300 ease-out"
            style={{ width: `${progressPct}%` }}
            data-testid="onboarding-progress"
          />
        </div>
        <p className="mt-2 text-xs text-[#8A8494]" data-testid="onboarding-step-label">
          {stageDef ? `Step ${step + 1} of ${totalSteps}` : "Step 1"}
          {stageDef ? ` · ${stageDef.title}` : ""}
        </p>
      </div>

      <main className="mx-auto grid w-full max-w-5xl gap-10 px-5 py-10 lg:grid-cols-[1fr_15rem]">
        <section key={step} className="animate-in fade-in slide-in-from-bottom-1 duration-300">
          {step === 0 ? (
            <>
              <h1 className="text-2xl font-bold tracking-tight text-[#121214] sm:text-3xl">
                What stage are you currently at?
              </h1>
              <p className="mt-2 text-sm text-[#5C5862]">
                Your answer shapes the questions Lumio asks next — and how your workspace is set up.
              </p>
              <div className="mt-6 grid gap-3 sm:grid-cols-2" role="radiogroup">
                {STAGES.map((s) => {
                  const selected = draft.stage === s.id;
                  return (
                    <button
                      key={s.id}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() => setDraft((d) => ({ ...d, stage: s.id, answers: d.stage === s.id ? d.answers : {} }))}
                      className={`group flex flex-col items-start gap-1 rounded-xl border p-4 text-left transition-colors duration-150 ${
                        selected
                          ? "border-[#121214] bg-white shadow-[0_0_0_1px_#121214]"
                          : "border-[#E8E4DD] bg-white hover:border-[#D5CFC5]"
                      }`}
                      data-testid={`onboarding-stage-${s.letter.toLowerCase()}`}
                    >
                      <span className="flex w-full items-center justify-between">
                        <span
                          className={`inline-flex h-7 w-7 items-center justify-center rounded-md font-mono text-xs font-bold ${
                            selected ? "bg-[#E5FF00] text-[#121214]" : "bg-[#F4F0EB] text-[#5C5862]"
                          }`}
                        >
                          {s.letter}
                        </span>
                        {selected ? <Check className="h-4 w-4 text-[#121214]" /> : null}
                      </span>
                      <span className="mt-2 text-sm font-semibold text-[#121214]">{s.title}</span>
                      <span className="text-xs leading-relaxed text-[#8A8494]">{s.blurb}</span>
                    </button>
                  );
                })}
              </div>
            </>
          ) : null}

          {isQuestion && currentQuestion ? (
            <>
              <p className="font-mono text-xs font-semibold text-[#6B4CFF]">
                Question {step} of {questions.length}
              </p>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-[#121214] sm:text-3xl" data-testid="onboarding-question">
                {currentQuestion}
              </h1>
              <Textarea
                autoFocus
                rows={5}
                value={currentAnswer}
                onChange={(e) =>
                  setDraft((d) => ({ ...d, answers: { ...d.answers, [currentQuestion]: e.target.value } }))
                }
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) advance();
                }}
                placeholder="Write freely — rough notes are perfect. You can edit everything later."
                className="mt-5 bg-white text-base"
                data-testid="onboarding-answer-input"
              />
              <p className="mt-2 text-xs text-[#8A8494]">Tip: ⌘/Ctrl + Enter to continue.</p>
            </>
          ) : null}

          {isName ? (
            <>
              <p className="font-mono text-xs font-semibold text-[#6B4CFF]">Last step</p>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-[#121214] sm:text-3xl">
                What should we call this project?
              </h1>
              <p className="mt-2 text-sm text-[#5C5862]">A working name is fine — you can rename it any time in Settings.</p>
              <Input
                autoFocus
                value={draft.projectName}
                onChange={(e) => setDraft((d) => ({ ...d, projectName: e.target.value }))}
                onKeyDown={(e) => e.key === "Enter" && advance()}
                placeholder="e.g. Kirana Connect"
                className="mt-5 h-12 bg-white text-base"
                data-testid="onboarding-project-name-input"
              />
              <div className="mt-6 rounded-xl border border-[#E8E4DD] bg-white p-4" data-testid="onboarding-summary">
                <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">Your answers</p>
                <ul className="mt-2 flex flex-col gap-2">
                  {questions.map((q, i) => (
                    <li key={q} className="text-sm">
                      <button className="text-left" onClick={() => go(i + 1)} data-testid={`onboarding-summary-edit-${i + 1}`}>
                        <span className="text-[#8A8494]">{q}</span>
                        <span className="block truncate text-[#121214]">{draft.answers[q] || "— skipped"}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          ) : null}

          {error ? (
            <p role="alert" className="mt-4 text-sm font-medium text-[#B42318]" data-testid="onboarding-error">
              {error}
            </p>
          ) : null}

          <div className="mt-8 flex items-center justify-between gap-3">
            <Button
              variant="outline"
              onClick={() => go(Math.max(0, step - 1))}
              disabled={step === 0}
              data-testid="onboarding-back-button"
            >
              <ArrowLeft className="h-4 w-4" /> Back
            </Button>
            <Button onClick={advance} disabled={complete.isPending} data-testid="onboarding-next-button">
              {isName ? (complete.isPending ? "Building your workspace…" : editProjectId ? "Save changes" : "Create my workspace") : "Continue"}
              {!isName ? <ArrowRight className="h-4 w-4" /> : null}
            </Button>
          </div>
        </section>

        <aside className="hidden flex-col items-center gap-3 lg:flex">
          <Lumio mood={mood} size="xl" />
          <p className="text-center text-xs leading-relaxed text-[#8A8494]">
            {step === 0
              ? "Hi, I'm Lumio. Let's figure out where you are."
              : isName
                ? "Nearly there. I'll set up your workspace from these answers."
                : "Every answer goes into your Business Brain, so you never have to repeat yourself."}
          </p>
        </aside>
      </main>
    </div>
  );
}
