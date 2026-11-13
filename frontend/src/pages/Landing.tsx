// Homepage — editorial, scroll-told version of lumioflow.io. Static by design:
// renders fully with no backend. No testimonials, no invented statistics.
import { useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion, useScroll, useSpring, useTransform, useMotionValue } from "motion/react";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { KURIQ_LINE, LineReveal, Marquee, Mark, Reveal, SiteLayout, TrialCTA } from "@/components/site/Site";
import { JOURNEY } from "@/components/site/journey";
import type { Stage } from "@/components/site/journey";

export default function Landing() {
  return (
    <SiteLayout testId="landing-page">
      <Hero />
      <Problem />
      <MeetLumio />
      <Journey />
      <Product />
      <Belief />
      <About />
      <Closing />
    </SiteLayout>
  );
}

function Hero() {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end start"] });
  const artY = useTransform(scrollYProgress, [0, 1], [0, reduce ? 0 : 160]);
  const textY = useTransform(scrollYProgress, [0, 1], [0, reduce ? 0 : -60]);
  const mx = useMotionValue(0);
  const my = useMotionValue(0);
  const rx = useSpring(useTransform(my, [-0.5, 0.5], [6, -6]), { stiffness: 120, damping: 18 });
  const ry = useSpring(useTransform(mx, [-0.5, 0.5], [-8, 8]), { stiffness: 120, damping: 18 });
  const onMove = (e: MouseEvent<HTMLDivElement>) => {
    if (reduce) return;
    const r = e.currentTarget.getBoundingClientRect();
    mx.set((e.clientX - r.left) / r.width - 0.5);
    my.set((e.clientY - r.top) / r.height - 0.5);
  };
  return (
    <section ref={ref} className="relative overflow-hidden bg-lime" data-testid="hero-section">
      <div className="mx-auto grid min-h-[calc(100svh-68px)] max-w-[1500px] items-center gap-6 px-[5vw] pb-24 pt-10 lg:grid-cols-[1.12fr_.88fr]">
        <motion.div style={{ y: textY }} className="relative z-10">
          <p className="kicker flex items-center gap-3" data-testid="hero-kicker"><i className="h-[2px] w-7 bg-ink" />The AI co-founder · by Kuriq Technologies</p>
          <h1 className="font-display mt-5 text-[clamp(60px,min(9vw,15svh),150px)] leading-[0.8]" data-testid="hero-title">
            <LineReveal lines={[
              "From",
              <span key="i"><Mark color="#FFFFFF" delay="0.7s">idea</Mark></span>,
              <span key="t" className="flex items-baseline gap-[0.18em]">to <span className="font-hand text-[0.28em] -rotate-6 text-violet">(yes, really)</span></span>,
              <span key="s"><Mark color="#6B3CFF" delay="1s" line>ship it.</Mark></span>,
            ]} />
          </h1>
          <p className="mt-8 max-w-[46ch] text-[clamp(16px,1.35vw,19px)] leading-relaxed text-ink/85">
            LumioFlow turns messy ideas into something worth building — research, validation, strategy, numbers, brand and launch in one workspace with an AI co-founder that remembers everything.
          </p>
          <div className="mt-9 flex flex-col items-start gap-5">
            <TrialCTA testId="hero-start" />
            <span className="font-hand -rotate-3 pl-2 text-[22px]">no perfect plans required.</span>
          </div>
        </motion.div>

        <motion.div style={{ y: artY }} className="relative grid min-h-[420px] place-items-center lg:min-h-[640px]" onMouseMove={onMove}
          onMouseLeave={() => { mx.set(0); my.set(0); }} data-testid="hero-art">
          <div className="absolute aspect-square w-[min(84vw,560px)] rounded-full bg-white" />
          <div className="font-hand absolute left-[2%] top-[14%] z-20 -rotate-[7deg] text-[24px] leading-[1.05]">every big thing<br />starts somewhere.<span className="block text-[34px]">↘</span></div>
          <span className="absolute right-[6%] top-[8%] z-20 animate-lf-spin text-[76px] leading-none text-violet" aria-hidden="true">✱</span>
          <motion.img src="/lumio/cut/lumio-hero-scene.webp" alt="Lumio, the neon-lime mascot, sketching an idea in a notebook"
            style={{ rotateX: rx, rotateY: ry, transformPerspective: 900 }}
            className="relative z-10 w-[min(520px,88%)] animate-lf-float drop-shadow-[0_28px_18px_rgba(11,11,11,.16)]" draggable={false} />
          <div className="font-display absolute bottom-[10%] right-[2%] z-20 rotate-[4deg] bg-ink px-4 py-3 text-[18px] leading-[0.9] text-lime shadow-[8px_8px_0_#6B3CFF] transition-transform duration-300 hover:rotate-[-2deg] hover:scale-105">
            Start<br />somewhere.
          </div>
        </motion.div>
      </div>
      <Marquee className="absolute inset-x-0 bottom-0 bg-lime" items={["Idea", "Discover", "Validate", "Strategize", "Build", "Launch", "Grow", "Ship it. *"]} />
    </section>
  );
}

function Problem() {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const a = useTransform(scrollYProgress, [0, 1], [reduce ? 0 : 50, reduce ? 0 : -50]);
  const b = useTransform(scrollYProgress, [0, 1], [reduce ? 0 : -30, reduce ? 0 : 40]);
  return (
    <section className="bg-white px-[5vw] py-[clamp(80px,11vw,140px)]" data-testid="problem-section">
      <div className="mx-auto max-w-[1500px]">
        <p className="kicker">01 — The problem</p>
        <div className="mt-10 grid items-center gap-[7vw] lg:grid-cols-2">
          <div>
            <h2 className="font-display text-[clamp(54px,7vw,112px)] leading-[0.84]">
              <LineReveal lines={["Good ideas", <span key="s">get <Mark>stuck.</Mark></span>]} />
            </h2>
            <Reveal delay={0.15}>
              <p className="mt-8 max-w-[44ch] text-lg leading-relaxed text-ink/75">
                Research lives in one tab, the pitch in another, the numbers in a spreadsheet nobody opens. The idea doesn't fail — it just never gets a next step.
              </p>
            </Reveal>
          </div>
          <div ref={ref} className="lf-grid-bg relative min-h-[460px] overflow-hidden border border-ink/15 bg-[#F7F7F4]" data-testid="messy-board">
            <motion.div style={{ y: a }} className="font-hand absolute left-[7%] top-[10%] z-10 -rotate-[5deg] bg-lime px-5 py-4 text-[24px] leading-[1.1] shadow-[4px_6px_0_rgba(11,11,11,.1)]">newsletter?<br />tool?<br />both??</motion.div>
            <motion.div style={{ y: b }} className="font-hand absolute right-[7%] top-[15%] z-10 rotate-[5deg] bg-[#FF5DA8] px-5 py-4 text-[24px] leading-[1.1] shadow-[4px_6px_0_rgba(11,11,11,.1)]">talk to 10 users<br /><small className="text-[0.75em]">(still haven't)</small></motion.div>
            <motion.div style={{ y: a }} className="font-hand absolute bottom-[12%] left-[16%] z-10 rotate-[2deg] border border-ink/15 bg-white px-5 py-4 text-[24px] leading-[1.1] shadow-[4px_6px_0_rgba(11,11,11,.1)]">pricing: ???<br />launch: soon<br />soon: when?</motion.div>
            <img src="/lumio/cut/lumio-confused.webp" alt="Lumio studying blank cards with a magnifying glass" className="absolute bottom-0 right-[6%] z-20 w-[200px] animate-lf-wiggle sm:w-[230px]" draggable={false} />
            <span className="absolute bottom-[22%] right-[38%] z-20 -rotate-[22deg] text-[72px] leading-none" aria-hidden="true">↗</span>
          </div>
        </div>
      </div>
    </section>
  );
}

function MeetLumio() {
  return (
    <section className="bg-ink px-[5vw] py-[clamp(80px,11vw,140px)] text-white" data-testid="meet-lumio-section">
      <div className="mx-auto grid max-w-[1500px] items-center gap-[8vw] lg:grid-cols-[.9fr_1.1fr]">
        <Reveal className="relative grid min-h-[420px] place-items-center overflow-hidden lg:min-h-[560px]">
          <div className="absolute aspect-square w-[85%] rounded-full bg-lime" />
          <img src="/lumio/lumio-waving.webp" alt="Lumio waving hello" className="relative z-10 w-[70%] animate-lf-float drop-shadow-[0_25px_20px_rgba(0,0,0,.3)]" draggable={false} />
          <span className="absolute right-[6%] top-[6%] z-20 animate-lf-spin text-[92px] leading-none text-violet" aria-hidden="true">*</span>
        </Reveal>
        <div>
          <p className="kicker text-white/55">02 — Meet Lumio</p>
          <h2 className="font-display mt-6 text-[clamp(50px,6.6vw,104px)] leading-[0.84]">
            <LineReveal lines={["You bring", "the idea.", <span key="a" className="text-lime">Lumio brings</span>, <span key="b" className="text-lime">the “now what?”</span>]} />
          </h2>
          <Reveal delay={0.2}>
            <p className="mt-8 max-w-[48ch] text-lg leading-relaxed text-white/70">
              Not another chatbot. Not another dashboard. Lumio knows your project, your stage and everything you've saved — so it can challenge weak assumptions, spot risks and suggest the next practical move.
            </p>
            <p className="font-hand mt-8 -rotate-2 text-[22px] text-white">smart enough to trust.<br />playful enough to explore.</p>
          </Reveal>
        </div>
      </div>
    </section>
  );
}

function Journey() {
  const [active, setActive] = useState(0);
  const refs = useRef<(HTMLElement | null)[]>([]);
  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => {
        const hit = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (hit) setActive(Number((hit.target as HTMLElement).dataset.index));
      },
      { threshold: [0.35, 0.55, 0.75], rootMargin: "-10% 0px -20% 0px" },
    );
    refs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);
  const stage = JOURNEY[active];
  return (
    <section id="journey" className="relative bg-[#F7F7F4]" data-testid="journey-section">
      <div className="grid lg:grid-cols-[48%_52%]">
        <div className="sticky top-[68px] hidden h-[calc(100svh-68px)] min-h-[640px] flex-col justify-center overflow-hidden px-[5vw] py-14 transition-colors duration-700 lg:flex"
          style={{ background: stage.bg, color: stage.fg }} data-testid="journey-sticky">
          <p className="kicker opacity-70">03 — The founder journey</p>
          <h2 className="font-display mt-5 text-[clamp(54px,6.4vw,100px)] leading-[0.82]">From <span style={{ color: stage.accent }}>idea</span><br />to <span style={{ color: stage.accent }}>ship it.</span></h2>
          <p className="font-hand mt-3 text-[22px]">Lumio moves with you. Keep scrolling.</p>
          <div className="relative mt-4 grid flex-1 place-items-center">
            <motion.span key={stage.title} initial={{ opacity: 0, scale: 0.85, rotate: -12 }} animate={{ opacity: 1, scale: 1, rotate: -7 }} transition={{ duration: 0.5 }}
              className="font-display absolute text-[clamp(60px,8.5vw,132px)] leading-none" style={{ color: stage.word }} data-testid="journey-stage-word">{stage.title}</motion.span>
            <motion.img key={stage.image} src={stage.image} alt={`Lumio — ${stage.title.toLowerCase()}`} initial={{ opacity: 0, y: 24, scale: 0.94 }} animate={{ opacity: 1, y: 0, scale: 1 }}
              transition={{ duration: 0.45, ease: [0.2, 0.7, 0.1, 1] }} className="relative z-10 w-[min(340px,62%)] drop-shadow-[0_22px_18px_rgba(11,11,11,.2)]" draggable={false} />
            <div className="absolute bottom-[8%] h-7 w-52 rounded-full bg-black/15 blur-[4px]" />
          </div>
          <div className="flex gap-2" aria-hidden="true">
            {JOURNEY.map((s, i) => <span key={s.title} className="h-1.5 flex-1 transition-colors duration-500" style={{ background: i <= active ? stage.fg : "currentColor", opacity: i <= active ? 1 : 0.18 }} />)}
          </div>
        </div>
        <div className="px-[6vw] py-16 lg:py-[20vh] lg:pl-[6vw] lg:pr-[8vw]">
          <div className="mb-14 lg:hidden">
            <p className="kicker">03 — The founder journey</p>
            <h2 className="font-display mt-4 text-[clamp(48px,12vw,80px)] leading-[0.84]">From <span className="text-violet">idea</span><br />to <span className="text-violet">ship it.</span></h2>
          </div>
          {JOURNEY.map((s, i) => (
            <article key={s.title} ref={(el) => { refs.current[i] = el; }} data-index={i}
              className={`flex min-h-[auto] flex-col justify-center border-t-2 border-ink/10 py-14 transition-opacity duration-500 first:border-t-0 lg:min-h-[78vh] lg:py-0 ${i === active ? "lg:opacity-100" : "lg:opacity-30"}`}
              data-testid={`journey-step-${s.key}`}>
              <div className="mb-6 flex items-center gap-4 lg:hidden" style={{ background: s.bg, color: s.fg }}>
                <img src={s.image} alt="" className="h-28 w-28 object-contain" />
                <span className="font-display text-4xl">{s.title}</span>
              </div>
              <span className="kicker">{s.num} — {s.title}</span>
              <h3 className="font-display mt-4 break-words text-[clamp(46px,5.4vw,92px)] leading-[0.82]">{s.title}</h3>
              <p className="mt-5 max-w-[38ch] text-lg leading-relaxed">{s.copy}</p>
              <StageVisual stage={s} />
              <p className="mt-6 text-sm font-semibold text-ink/60">In LumioFlow: {s.modules.join(" · ")}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

/** Each stage gets its own small visual language built from real product concepts. */
function StageVisual({ stage }: { stage: Stage }) {
  const box = "mt-8 max-w-[480px] border-2 border-ink bg-white";
  switch (stage.key) {
    case "discover":
      return (
        <div className={`${box} p-4`}>
          {["Market overview", "Customer problems", "Competitor landscape", "Risks & limitations"].map((t, i) => (
            <div key={t} className="flex items-center justify-between border-b border-ink/10 py-2 text-sm last:border-0">
              <span>{t}</span><span className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${i % 2 ? "bg-violet/10 text-violet" : "bg-lime"}`}>{i % 2 ? "assumption" : "to verify"}</span>
            </div>
          ))}
        </div>
      );
    case "validate":
      return (
        <div className={`${box} grid grid-cols-3 text-center text-xs font-bold uppercase tracking-wider`}>
          {["Hypothesis", "Experiment", "Result"].map((t, i) => (
            <div key={t} className={`border-r-2 border-ink px-2 py-6 last:border-r-0 ${i === 2 ? "bg-violet text-white" : ""}`}>{t}</div>
          ))}
        </div>
      );
    case "strategize":
      return (
        <div className={`${box} grid grid-cols-3`}>
          {["Partners", "Activities", "Value", "Channels", "Customers", "Revenue"].map((t, i) => (
            <div key={t} className={`border-b-2 border-r-2 border-ink px-3 py-4 text-xs font-semibold [&:nth-child(3n)]:border-r-0 [&:nth-child(n+4)]:border-b-0 ${i === 2 ? "bg-lime" : ""}`}>{t}</div>
          ))}
        </div>
      );
    case "build":
      return (
        <div className="mt-8 flex max-w-[480px] flex-wrap gap-2">
          {["Brand voice", "Mission", "MVP scope", "PRD", "User stories", "Roadmap"].map((t, i) => (
            <span key={t} className={`border-2 border-ink px-3 py-2 text-sm font-semibold transition-transform duration-200 hover:-translate-y-1 ${i % 3 === 0 ? "bg-ink text-lime" : "bg-white"}`} style={{ rotate: `${(i % 2 ? 1 : -1) * (i + 1)}deg` }}>{t}</span>
          ))}
        </div>
      );
    case "launch":
      return (
        <div className={`${box} p-4`}>
          <div className="relative flex justify-between pt-3">
            <span className="absolute inset-x-1 top-[18px] h-[2px] bg-ink" />
            {["Pre-launch", "Launch week", "Post-launch"].map((t, i) => (
              <span key={t} className="relative flex flex-col items-center gap-2 text-xs font-semibold">
                <span className={`h-3.5 w-3.5 border-2 border-ink ${i === 1 ? "bg-tangerine" : "bg-white"}`} />{t}
              </span>
            ))}
          </div>
        </div>
      );
    default:
      return (
        <div className={`${box} p-4 text-sm`}>
          {["Daily goals", "Monthly goals", "Quarterly goals"].map((t, i) => (
            <div key={t} className="py-1.5">
              <div className="flex justify-between text-xs font-semibold"><span>{t}</span><span className="text-ink/50">your targets</span></div>
              <div className="mt-1 h-2 bg-ink/10"><div className="h-full bg-ink" style={{ width: `${30 + i * 22}%` }} /></div>
            </div>
          ))}
        </div>
      );
  }
}

const MODULES = [
  ["01", "AI Co-Founder", "Conversations grounded in your project, stage and Business Brain."],
  ["02", "Discover", "Research briefs where every claim is marked as fact or assumption."],
  ["03", "Validate", "Hypotheses, experiments and the results you record."],
  ["04", "Strategy", "Canvas, positioning, pricing, go-to-market and roadmap — editable."],
  ["05", "Financials", "Real formulas on your inputs. Break-even, cash flow, unit economics. INR default."],
  ["06", "Brand & Product", "Voice, mission, taglines, MVP scope, PRD and user stories."],
  ["07", "Launch", "A phased plan and a checklist that turns into tasks."],
  ["08", "Business Brain", "Everything you've decided, searchable. Upload PDFs and docs."],
  ["09", "Tasks & goals", "Daily priorities with deadlines; daily, monthly, quarterly goals."],
];

function Product() {
  return (
    <section className="bg-white px-[5vw] py-[clamp(80px,11vw,140px)]" data-testid="product-section">
      <div className="mx-auto max-w-[1500px]">
        <p className="kicker">04 — The product</p>
        <div className="mb-14 mt-7 flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
          <h2 className="font-display text-[clamp(54px,7vw,108px)] leading-[0.82]"><LineReveal lines={["You build.", <span key="t" className="text-violet">Lumio thinks.</span>]} /></h2>
          <Reveal delay={0.1}><p className="max-w-[38ch] text-lg leading-relaxed">One intelligent workspace. Every module shares the same project context, so research feeds validation and validation feeds strategy.</p></Reveal>
        </div>
        <div className="grid border-y-2 border-ink sm:grid-cols-2 lg:grid-cols-3" data-testid="product-grid">
          {MODULES.map(([n, t, c], i) => (
            <Link key={t} to="/features" className={`group flex min-h-[230px] flex-col border-b border-ink/20 p-7 transition-colors duration-300 hover:bg-ink hover:text-white sm:border-r lg:[&:nth-child(3n)]:border-r-0 ${i === 4 ? "bg-lime" : ""}`} data-testid={`product-module-${i}`}>
              <div className="flex items-center justify-between"><span className="kicker">{n}</span><ArrowUpRight className="h-5 w-5 transition-transform duration-300 group-hover:-translate-y-1 group-hover:translate-x-1 group-hover:text-lime" /></div>
              <h3 className="font-display mt-auto text-[clamp(28px,2.6vw,40px)] leading-[0.9]">{t}</h3>
              <p className="mt-3 max-w-[34ch] text-[15px] leading-relaxed opacity-80">{c}</p>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}

function Belief() {
  return (
    <section className="relative overflow-hidden bg-white px-[5vw] pb-[clamp(80px,10vw,130px)] text-center" data-testid="belief-section">
      <span className="absolute left-[8%] top-0 animate-lf-spin text-[120px] leading-none text-lime [text-shadow:0_0_1px_#0B0B0B]" aria-hidden="true">✱</span>
      <h2 className="font-display relative mx-auto text-[clamp(48px,7.5vw,120px)] leading-[0.84]"><LineReveal lines={["Founders have", <span key="t">enough <Mark>tabs</Mark> open.</span>]} /></h2>
      <Reveal className="mx-auto mt-6 w-[220px]"><img src="/lumio/cut/lumio-focused.webp" alt="Lumio working at a compact laptop" className="w-full animate-lf-float" draggable={false} /></Reveal>
      <p className="mx-auto mt-4 max-w-[36ch] text-xl">One place for the thinking, the decisions and the next move.</p>
    </section>
  );
}

function About() {
  return (
    <section id="about" className="bg-paper px-[5vw] py-[clamp(80px,10vw,130px)]" data-testid="about-section">
      <div className="mx-auto grid max-w-[1500px] items-center gap-12 lg:grid-cols-[1.1fr_.9fr]">
        <div>
          <p className="kicker">05 — About</p>
          <h2 className="font-display mt-6 text-[clamp(44px,5.6vw,88px)] leading-[0.86]">LumioFlow<br /><span className="font-display-narrow normal-case text-[0.55em] tracking-[-0.02em] text-ink/70">— by Kuriq Technologies</span></h2>
          <Reveal delay={0.1}>
            <p className="mt-8 max-w-[52ch] text-lg leading-relaxed">{KURIQ_LINE} LumioFlow is developed, owned and operated by Kuriq Technologies — built for founders who want a thinking partner, not another blank document.</p>
            <p className="mt-4 max-w-[52ch] text-[15px] leading-relaxed text-ink/70">Your projects are private to your account and isolated per user. Your data stays yours — during the trial and after it.</p>
          </Reveal>
        </div>
        <Reveal delay={0.15}>
          <div className="relative overflow-hidden bg-ink p-10 sm:p-14" data-testid="about-kuriq-panel">
            <div className="absolute -right-16 -top-16 h-56 w-56 rounded-full bg-violet/70 blur-2xl" aria-hidden="true" />
            <div className="absolute -bottom-20 left-10 h-44 w-44 rounded-full bg-kuriq-lime/50 blur-2xl" aria-hidden="true" />
            <p className="kicker relative text-white/50">Parent company</p>
            <img src="/brand/kuriq-logo-on-black.png" alt="Kuriq Technologies" className="relative mt-6 h-auto w-full max-w-[360px]" draggable={false} />
            <p className="relative mt-8 text-sm leading-relaxed text-white/65">LumioFlow is a product brand within the Kuriq Technologies ecosystem.</p>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

function Closing() {
  return (
    <section className="border-b border-white/10 bg-ink px-[5vw] py-[clamp(90px,12vw,150px)] text-white" data-testid="closing-section">
      <div className="mx-auto max-w-[1500px]">
        <p className="kicker text-white/55">Your AI co-founder</p>
        <h2 className="font-display mt-6 text-[clamp(56px,9vw,150px)] leading-[0.8]"><LineReveal lines={["Make something", <span key="w" className="text-lime">worth building.</span>]} /></h2>
        <div className="mt-12 flex flex-col gap-6 sm:flex-row sm:items-center">
          <TrialCTA tone="dark" testId="closing-trial" />
          <Link to="/how-it-works" className="lf-link inline-flex items-center gap-2 self-start text-sm font-bold sm:self-auto" data-testid="closing-how-link">See how it works <ArrowRight className="h-4 w-4" /></Link>
        </div>
      </div>
    </section>
  );
}
