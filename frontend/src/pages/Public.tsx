// Public marketing pages: header/footer shell + Features, How it works, Pricing.
// Copy describes only what the product actually does — no testimonials or stats.
import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { Brain, Compass, FlaskConical, IndianRupee, ListChecks, MessageCircle, Palette, Rocket, Target } from "lucide-react";
import { useMe } from "@/lib/auth";
import { buttonVariants } from "@/components/ui/button";
import Lumio from "@/components/Lumio";
import PlanCards from "@/components/PlanCards";

export function PublicLayout({ children }: { children: ReactNode }) {
  const { data: me } = useMe();
  const link = ({ isActive }: { isActive: boolean }) =>
    `text-sm transition-colors duration-150 ${isActive ? "font-semibold text-[#121214]" : "text-[#5C5862] hover:text-[#121214]"}`;
  return (
    <div className="min-h-svh bg-[#FAF8F5] text-[#121214]">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-4 px-5">
        <Link to="/" className="flex items-center gap-2" data-testid="public-home-link">
          <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-8 w-8 object-contain" />
          <span className="text-base font-bold tracking-tight">LumioFlow</span>
        </Link>
        <nav className="hidden items-center gap-6 md:flex">
          <NavLink to="/features" className={link} data-testid="public-nav-features">Features</NavLink>
          <NavLink to="/how-it-works" className={link} data-testid="public-nav-how">How it works</NavLink>
          <NavLink to="/pricing" className={link} data-testid="public-nav-pricing">Pricing</NavLink>
        </nav>
        <div className="flex items-center gap-2">
          {me ? (
            <Link to="/dashboard" className={buttonVariants({ size: "sm" })} data-testid="public-open-workspace">Open workspace</Link>
          ) : (
            <>
              <Link to="/login" className={buttonVariants({ variant: "ghost", size: "sm" })} data-testid="landing-login-link">Log in</Link>
              <Link to="/register" className={buttonVariants({ size: "sm" })} data-testid="landing-register-link">Try Now</Link>
            </>
          )}
        </div>
      </header>
      {children}
      <footer className="border-t border-[#E8E4DD] py-8">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-5 text-xs text-[#8A8494]">
          <span>© {new Date().getFullYear()} LumioFlow — the AI co-founder for founders.</span>
          <span className="flex gap-4">
            <Link to="/features" className="hover:text-[#121214]">Features</Link>
            <Link to="/how-it-works" className="hover:text-[#121214]">How it works</Link>
            <Link to="/pricing" className="hover:text-[#121214]">Pricing</Link>
            <a href="mailto:notifications@lumioflow.io" className="hover:text-[#121214]" data-testid="footer-support-link">Support</a>
          </span>
        </div>
      </footer>
    </div>
  );
}

const FEATURES = [
  { icon: MessageCircle, name: "AI Co-Founder", copy: "Conversations grounded in your project, stage and Business Brain. It asks follow-ups, challenges weak assumptions and proposes next steps." },
  { icon: Compass, name: "Discover", copy: "Structured research briefs on a market, problem or idea — with every claim marked as an assumption to verify." },
  { icon: FlaskConical, name: "Validate", copy: "Falsifiable hypotheses, riskiest assumptions and an experiment tracker where you record real results." },
  { icon: Target, name: "Strategy", copy: "Editable business model canvas, SWOT, roadmap, pricing principles and go-to-market plays." },
  { icon: IndianRupee, name: "Financials", copy: "Projections, break-even, cash flow and unit economics calculated with standard formulas from your inputs. INR by default." },
  { icon: Palette, name: "Brand & Product", copy: "Positioning, voice, mission and taglines, plus MVP scope, PRD, roadmap and user-story documents." },
  { icon: Rocket, name: "Launch", copy: "A phased launch plan, a persistent checklist and one click to push items into your task list." },
  { icon: Brain, name: "Business Brain", copy: "Every answer, report and decision in one searchable knowledge base. Upload PDF, Word or text documents." },
  { icon: ListChecks, name: "Tasks & goals", copy: "Daily priorities with deadlines and priorities, plus daily, monthly and quarterly goals." },
];

function Section({ title, sub, children }: { title: string; sub: string; children: ReactNode }) {
  return (
    <main className="mx-auto w-full max-w-6xl px-5 pb-20 pt-10">
      <h1 className="text-3xl font-extrabold tracking-[-0.02em]">{title}</h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#5C5862]">{sub}</p>
      <div className="mt-10">{children}</div>
    </main>
  );
}

export function FeaturesPage() {
  return (
    <PublicLayout>
      <Section title="Everything a founder needs, connected" sub="Each module shares one project context, so research feeds validation, validation feeds strategy, and your co-founder sees all of it.">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" data-testid="features-grid">
          {FEATURES.map((f) => (
            <div key={f.name} className="rounded-xl border border-[#E8E4DD] bg-white p-5">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-[#121214] text-[#E5FF00]"><f.icon className="h-4 w-4" /></span>
              <h3 className="mt-3 text-base font-semibold">{f.name}</h3>
              <p className="mt-1 text-sm leading-relaxed text-[#5C5862]">{f.copy}</p>
            </div>
          ))}
        </div>
      </Section>
    </PublicLayout>
  );
}

export function HowItWorksPage() {
  const steps = [
    ["Create your account", "Your 30-day full-access trial starts immediately. No card, no plan to pick."],
    ["Tell Lumio where you are", "A short onboarding tuned to your stage: exploring an idea, building a startup, running a business, or just curious."],
    ["Build with your co-founder", "Research, validate, plan, model the numbers and shape the brand. Everything lands in your Business Brain."],
    ["Launch and track", "Turn plans into checklists, tasks and goals. Keep going on a plan that fits when your trial ends; your data is never deleted."],
  ];
  return (
    <PublicLayout>
      <Section title="How LumioFlow works" sub="From the first idea to launch day, in one workspace that remembers everything.">
        <ol className="grid gap-8 md:grid-cols-[1fr_16rem]">
          <div className="flex flex-col gap-6" data-testid="how-steps">
            {steps.map(([t, c], i) => (
              <li key={t} className="flex gap-4">
                <span className="font-mono text-sm font-semibold text-[#6B4CFF]">{String(i + 1).padStart(2, "0")}</span>
                <div><h3 className="text-base font-semibold">{t}</h3><p className="mt-1 text-sm leading-relaxed text-[#5C5862]">{c}</p></div>
              </li>
            ))}
          </div>
          <Lumio mood="building" size="xl" className="hidden md:block" />
        </ol>
        <Link to="/register" className={`${buttonVariants({ size: "lg" })} mt-10`} data-testid="how-try-now">Try Now — 30 days free</Link>
      </Section>
    </PublicLayout>
  );
}

export function PricingPage() {
  return (
    <PublicLayout>
      <Section title="Simple pricing, after a real trial" sub="Every new account gets 30 days of full access for ₹0, with no card required. When the trial ends, choose a monthly plan or the one-time Startup Foundation package. Your projects are always kept.">
        <PlanCards mode="public" />
        <p className="mt-6 text-xs text-[#8A8494]">Prices in INR. Monthly plans renew automatically each month until you cancel.</p>
      </Section>
    </PublicLayout>
  );
}
