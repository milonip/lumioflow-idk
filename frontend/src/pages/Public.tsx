// Public pages: Features, How it works, Pricing — same editorial identity as the homepage.
// Copy describes only what the product actually does — no testimonials or stats.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import PlanCards from "@/components/PlanCards";
import { LineReveal, Mark, Reveal, SiteLayout, TrialCTA } from "@/components/site/Site";
import { JOURNEY } from "@/components/site/journey";

/** Back-compat wrapper for any page still using the old name. */
export function PublicLayout({ children }: { children: ReactNode }) {
  return <SiteLayout>{children}</SiteLayout>;
}

function PageHero({ kicker, lines, sub, mascot, bg = "bg-white", testId }: { kicker: string; lines: ReactNode[]; sub: string; mascot: string; bg?: string; testId: string }) {
  return (
    <section className={`relative overflow-hidden px-[5vw] pb-16 pt-16 sm:pt-24 ${bg}`} data-testid={testId}>
      <div className="mx-auto grid max-w-[1500px] items-end gap-10 lg:grid-cols-[1.4fr_.6fr]">
        <div>
          <p className="kicker">{kicker}</p>
          <h1 className="font-display mt-6 text-[clamp(52px,8.4vw,136px)] leading-[0.82]"><LineReveal lines={lines} /></h1>
          <Reveal delay={0.2}><p className="mt-8 max-w-[52ch] text-lg leading-relaxed text-ink/80">{sub}</p></Reveal>
        </div>
        <Reveal delay={0.1} className="hidden justify-self-end lg:block">
          <img src={mascot} alt="Lumio" className="w-[280px] animate-lf-float drop-shadow-[0_22px_18px_rgba(11,11,11,.16)]" draggable={false} />
        </Reveal>
      </div>
    </section>
  );
}

const FEATURES = [
  { name: "AI Co-Founder", tag: "Qwen-powered conversation", copy: "Conversations grounded in your project, stage and Business Brain. It asks follow-ups, challenges weak assumptions and proposes practical next steps.", bullets: ["Remembers project context", "Cites your saved knowledge", "Clear message when AI isn't connected"] },
  { name: "Discover", tag: "Market & opportunity research", copy: "Structured research briefs on a market, problem or idea — with every claim marked as verified or an assumption to check.", bullets: ["Market overview", "Customer problems & personas", "Competitor landscape & risks"] },
  { name: "Validate", tag: "Evidence before building", copy: "Falsifiable hypotheses, riskiest assumptions, SWOT and an experiment tracker where you record real results.", bullets: ["Core hypothesis", "Suggested experiments", "Validation checklist"] },
  { name: "Strategy", tag: "DeepSeek-powered reasoning", copy: "Editable business model canvas, SWOT, roadmap, pricing principles and go-to-market plays you can revisit.", bullets: ["Business model canvas", "Go-to-market", "Roadmap"] },
  { name: "Financials", tag: "Real formulas, your inputs", copy: "Startup costs, revenue projections, P&L, cash flow, break-even and unit economics — calculated, never invented. INR by default.", bullets: ["Scenario planning ±30%", "Break-even estimate", "Currency switch"] },
  { name: "Brand & Product", tag: "Identity to MVP", copy: "Positioning, voice, mission, taglines — plus MVP scope, PRD, roadmap and user-story documents you can edit.", bullets: ["Brand kit", "PRD & user stories", "Feature prioritisation"] },
  { name: "Launch", tag: "Plan → checklist → tasks", copy: "A phased launch plan with a persistent checklist and one click to push items into your daily priorities.", bullets: ["Pre-launch checklist", "Timeline & milestones", "Content & email ideas"] },
  { name: "Business Brain", tag: "BGE-M3 semantic search", copy: "Every answer, report and decision in one searchable knowledge base. Upload PDF, Word or text documents.", bullets: ["Search & categories", "Document upload", "Feeds every AI answer"] },
  { name: "Monday digest", tag: "Your week, in one email", copy: "Every Monday at 9:00 in your timezone: outstanding and completed tasks, goal progress, risks and suggested next actions.", bullets: ["Built from your real data", "Opt out any time", "AI note when connected"] },
];

export function FeaturesPage() {
  return (
    <SiteLayout testId="features-page">
      <PageHero testId="features-hero" kicker="Features" mascot="/lumio/cut/lumio-building.webp" bg="bg-lime"
        lines={["Everything", <span key="a">a founder needs,</span>, <span key="b"><Mark color="#FFFFFF">connected.</Mark></span>]}
        sub="Each module shares one project context, so research feeds validation, validation feeds strategy, and your co-founder sees all of it." />
      <section className="bg-white px-[5vw] py-20" data-testid="features-grid">
        <div className="mx-auto max-w-[1500px] border-t-2 border-ink">
          {FEATURES.map((f, i) => (
            <Reveal key={f.name} y={24}>
              <article className="group grid gap-6 border-b-2 border-ink py-10 transition-colors duration-300 hover:bg-[#F7F7F4] md:grid-cols-[90px_1.1fr_1fr] md:px-4" data-testid={`feature-row-${i}`}>
                <span className="kicker pt-3">{String(i + 1).padStart(2, "0")}</span>
                <div>
                  <h2 className="font-display text-[clamp(38px,4.6vw,72px)] leading-[0.86] transition-colors duration-300 group-hover:text-violet">{f.name}</h2>
                  <p className="font-hand mt-2 text-[21px] text-ink/70">{f.tag}</p>
                </div>
                <div>
                  <p className="text-[16px] leading-relaxed">{f.copy}</p>
                  <ul className="mt-4 flex flex-wrap gap-2">
                    {f.bullets.map((b) => <li key={b} className="border border-ink/25 px-2.5 py-1 text-xs font-semibold">{b}</li>)}
                  </ul>
                </div>
              </article>
            </Reveal>
          ))}
        </div>
        <div className="mx-auto mt-16 max-w-[1500px]"><TrialCTA testId="features-trial" /></div>
      </section>
    </SiteLayout>
  );
}

export function HowItWorksPage() {
  const steps = [
    ["Create your account", "Your 30-day full-access trial starts immediately. No card, no plan to pick."],
    ["Tell Lumio where you are", "A short onboarding tuned to your stage: exploring an idea, building a startup, running a business, or just curious."],
    ["Work through the journey", "Discover, validate, strategize, build and launch — everything you create lands in your Business Brain."],
    ["Keep going", "Every Monday a digest shows progress, risks and the next move. When the trial ends, pick a plan — your data is never deleted."],
  ];
  return (
    <SiteLayout testId="how-page">
      <PageHero testId="how-hero" kicker="How it works" mascot="/lumio/cut/lumio-hero-point.webp"
        lines={["How", <span key="a"><Mark>LumioFlow</Mark></span>, "works."]}
        sub="From the first idea to launch day — and the Mondays after — in one workspace that remembers everything." />
      <section className="bg-ink px-[5vw] py-20 text-white" data-testid="how-steps">
        <ol className="mx-auto grid max-w-[1500px] gap-px bg-white/15 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map(([t, c], i) => (
            <li key={t} className="bg-ink p-8 transition-colors duration-300 hover:bg-[#151515]">
              <Reveal delay={i * 0.08}>
                <span className="font-display text-[64px] leading-none text-lime">{String(i + 1).padStart(2, "0")}</span>
                <h2 className="font-display-narrow mt-6 text-2xl">{t}</h2>
                <p className="mt-3 text-[15px] leading-relaxed text-white/70">{c}</p>
              </Reveal>
            </li>
          ))}
        </ol>
      </section>
      <section className="bg-white" data-testid="how-journey">
        {JOURNEY.map((s, i) => (
          <div key={s.key} style={{ background: s.bg, color: s.fg }} className="px-[5vw] py-16" data-testid={`how-stage-${s.key}`}>
            <div className={`mx-auto flex max-w-[1500px] flex-col items-center gap-8 md:flex-row ${i % 2 ? "md:flex-row-reverse" : ""}`}>
              <Reveal className="shrink-0"><img src={s.image} alt={`Lumio — ${s.title}`} className="w-[200px] animate-lf-float sm:w-[240px]" draggable={false} /></Reveal>
              <Reveal delay={0.1} className={`flex-1 ${i % 2 ? "md:text-right" : ""}`}>
                <span className="kicker opacity-70">{s.num} — stage</span>
                <h2 className="font-display mt-3 text-[clamp(56px,8vw,128px)] leading-[0.8]">{s.title}</h2>
                <p className={`mt-4 max-w-[44ch] text-lg leading-relaxed ${i % 2 ? "md:ml-auto" : ""}`}>{s.copy}</p>
                <p className="font-hand mt-3 text-[22px] opacity-80">{s.modules.join(" + ")}</p>
              </Reveal>
            </div>
          </div>
        ))}
      </section>
      <section className="bg-white px-[5vw] py-20">
        <div className="mx-auto flex max-w-[1500px] flex-col gap-6 sm:flex-row sm:items-center">
          <TrialCTA testId="how-try" />
          <Link to="/pricing" className="lf-link inline-flex items-center gap-2 self-start text-sm font-bold" data-testid="how-pricing-link">See pricing <ArrowRight className="h-4 w-4" /></Link>
        </div>
      </section>
    </SiteLayout>
  );
}

export function PricingPage() {
  return (
    <SiteLayout testId="pricing-page">
      <PageHero testId="pricing-hero" kicker="Pricing" mascot="/lumio/cut/lumio-celebrating.webp"
        lines={["Try it all.", <span key="a">Then <Mark color="#E5FF00">choose.</Mark></span>]}
        sub="Every new account gets 30 days of full access for ₹0 — no card required. After the trial, choose a monthly plan or the one-time Startup Foundation package. Your projects are always kept." />
      <section className="bg-white px-[5vw] pb-24" data-testid="pricing-plans">
        <div className="mx-auto max-w-[1500px]">
          <div className="mb-10"><TrialCTA tone="lime" testId="pricing-trial" /></div>
          <PlanCards mode="public" />
          <p className="mt-6 text-xs text-ink/55">Prices in INR, inclusive of the listed amount. Monthly plans renew automatically each month until you cancel. Payments are processed securely by Razorpay.</p>
        </div>
      </section>
    </SiteLayout>
  );
}
