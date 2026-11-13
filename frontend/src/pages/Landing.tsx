// Marketing landing page. Static by design — must render fully with no backend.
import { Link, Navigate } from "react-router-dom";
import { Compass, FlaskConical, IndianRupee, MessageCircle, Palette, Rocket, Target } from "lucide-react";
import { Splash, useMe } from "@/lib/auth";
import { buttonVariants } from "@/components/ui/button";
import Lumio from "@/components/Lumio";

const MODULES = [
  { icon: Compass, name: "Discover", copy: "Research a market, a problem or an idea — and get a working brief with what to verify, not invented numbers." },
  { icon: FlaskConical, name: "Validate", copy: "Turn conviction into evidence: hypotheses, assumptions, experiments and honest kill criteria." },
  { icon: Target, name: "Strategy", copy: "Business model canvas, pricing, GTM and a roadmap you can actually edit and revisit." },
  { icon: IndianRupee, name: "Financials", copy: "Real formulas on your real inputs: projections, break-even, unit economics. INR by default." },
  { icon: Palette, name: "Brand & Product", copy: "Positioning, voice and messaging — plus MVP scope, PRD and user stories." },
  { icon: Rocket, name: "Launch", copy: "A dated launch plan with a checklist you can push straight into your daily tasks." },
];

export default function Landing() {
  const { data: me, isLoading } = useMe();
  if (isLoading) return <Splash label="Waking Lumio up…" />;
  if (me) return <Navigate to="/dashboard" replace />;

  return (
    <div className="min-h-svh bg-[#FAF8F5] text-[#121214]" data-testid="landing-page">
      {/* Header */}
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5">
        <div className="flex items-center gap-2">
          <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-8 w-8 object-contain" />
          <span className="text-base font-bold tracking-tight">LumioFlow</span>
        </div>
        <nav className="flex items-center gap-2">
          <Link to="/login" className={buttonVariants({ variant: "ghost", size: "sm" })} data-testid="landing-login-link">
            Log in
          </Link>
          <Link to="/register" className={buttonVariants({ size: "sm" })} data-testid="landing-register-link">
            Start building
          </Link>
        </nav>
      </header>

      {/* Hero — asymmetric split */}
      <section className="mx-auto grid w-full max-w-6xl items-center gap-10 px-5 pb-16 pt-10 lg:grid-cols-[7fr_5fr] lg:pt-16">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full border border-[#E5FF00]/60 bg-[#F5FCC2] px-3 py-1 text-xs font-semibold text-[#3D4400]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#121214]" />
            The founder operating system
          </span>
          <h1 className="mt-5 max-w-xl text-3xl font-extrabold leading-tight tracking-[-0.025em] sm:text-4xl">
            You bring the idea.
            <br />
            Lumio brings the co-founder.
          </h1>
          <p className="mt-4 max-w-lg text-base leading-relaxed text-[#5C5862]">
            LumioFlow turns a rough idea into a researched, validated, costed and launched business — one
            workspace that remembers everything about your venture, with an AI co-founder that knows your context.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Link to="/register" className={buttonVariants({ size: "lg" })} data-testid="hero-start-button">
              Create your workspace
            </Link>
            <Link to="/login" className={buttonVariants({ variant: "outline", size: "lg" })} data-testid="hero-login-button">
              I already have an account
            </Link>
          </div>
          <p className="mt-4 text-xs text-[#8A8494]">Free while in preview · No credit card · Your data stays yours</p>
        </div>
        <div className="relative mx-auto max-w-sm lg:max-w-none">
          <div className="rounded-2xl border border-[#E8E4DD] bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
            <Lumio mood="heroScene" size="xl" className="mx-auto" />
            <div className="mt-4 rounded-lg bg-[#121214] p-4">
              <p className="text-sm font-semibold text-white">“What would you like to move forward today?”</p>
              <p className="mt-1 text-xs text-[#A8A4B2]">Lumio, your AI co-founder — it reads your Business Brain, not generic prompts.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Modules */}
      <section className="border-y border-[#E8E4DD] bg-white py-16">
        <div className="mx-auto w-full max-w-6xl px-5">
          <h2 className="text-2xl font-bold tracking-tight">Every step, one connected workspace</h2>
          <p className="mt-2 max-w-xl text-sm text-[#5C5862]">
            Modules share the same project context — research feeds validation, validation feeds strategy, strategy
            feeds the plan. No copy-pasting between tools.
          </p>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {MODULES.map((m) => (
              <div
                key={m.name}
                className="rounded-xl border border-[#E8E4DD] p-5 transition-colors duration-150 hover:border-[#D5CFC5]"
                data-testid={`landing-module-${m.name.toLowerCase().replace(/[^a-z]+/g, "-")}`}
              >
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-[#121214] text-[#E5FF00]">
                  <m.icon className="h-4.5 w-4.5" />
                </span>
                <h3 className="mt-3 text-base font-semibold">{m.name}</h3>
                <p className="mt-1 text-sm leading-relaxed text-[#5C5862]">{m.copy}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="mx-auto w-full max-w-6xl px-5 py-16">
        <h2 className="text-2xl font-bold tracking-tight">From idea to company, in three moves</h2>
        <div className="mt-8 grid gap-6 md:grid-cols-3">
          {[
            { step: "01", title: "Tell Lumio where you are", copy: "A short onboarding tuned to your stage — exploring, building, running, or just curious. Your answers become your Business Brain." },
            { step: "02", title: "Build with your co-founder", copy: "Research, validate, plan and model with an AI that knows your project and challenges weak assumptions." },
            { step: "03", title: "Launch and track", copy: "Turn the plan into dated checklists and daily priorities. Ship, learn, repeat." },
          ].map((s) => (
            <div key={s.step} className="flex gap-4">
              <span className="font-mono text-sm font-semibold text-[#6B4CFF]">{s.step}</span>
              <div>
                <h3 className="text-base font-semibold">{s.title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-[#5C5862]">{s.copy}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto w-full max-w-6xl px-5 pb-20">
        <div className="flex flex-col items-start justify-between gap-6 rounded-2xl bg-[#121214] p-8 sm:flex-row sm:items-center sm:p-10">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-white">Start with the idea you keep coming back to.</h2>
            <p className="mt-2 max-w-md text-sm text-[#A8A4B2]">
              Lumio walks in with you — and it remembers the whole journey.
            </p>
          </div>
          <Link
            to="/register"
            className={`${buttonVariants({ size: "lg" })} shrink-0`}
            data-testid="cta-register-button"
          >
            Create your workspace
          </Link>
        </div>
      </section>

      <footer className="border-t border-[#E8E4DD] py-8">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 text-xs text-[#8A8494]">
          <span>© {new Date().getFullYear()} LumioFlow — the AI co-founder for founders.</span>
          <span className="flex items-center gap-1.5">
            Built with <MessageCircle className="h-3.5 w-3.5 text-[#6B4CFF]" /> by Lumio
          </span>
        </div>
      </footer>
    </div>
  );
}
