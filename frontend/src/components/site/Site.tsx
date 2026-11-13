// Public website shell — LumioFlow's editorial identity inside the Kuriq Technologies
// ecosystem: Archivo wide display type, Instrument Sans body, Caveat annotations,
// black / neon-lime / violet, the Lumio mascot as the main character.
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { motion, useReducedMotion } from "motion/react";
import { ArrowRight, Menu, X } from "lucide-react";
import { useMe } from "@/lib/auth";

export const KURIQ_LINE = "An AI-powered founder operating system by Kuriq Technologies.";

export function Wordmark({ dark = false, byline = false }: { dark?: boolean; byline?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <img src="/brand/lumioflow-mark.webp" alt="" className="h-9 w-9 object-contain" draggable={false} />
      <span className="flex flex-col leading-none">
        <span className={`font-display text-[22px] leading-[0.8] ${dark ? "text-white" : "text-ink"}`}>
          LumioFlow<span className="text-violet">*</span>
        </span>
        {byline ? (
          <span className={`mt-1 text-[10px] font-semibold tracking-[0.08em] ${dark ? "text-white/55" : "text-ink/55"}`} data-testid="brand-byline">
            by Kuriq Technologies
          </span>
        ) : null}
      </span>
    </span>
  );
}

const NAV = [
  { to: "/features", label: "Features", id: "features" },
  { to: "/how-it-works", label: "How it works", id: "how" },
  { to: "/pricing", label: "Pricing", id: "pricing" },
];

export function SiteHeader() {
  const { data: me } = useMe();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  useEffect(() => setOpen(false), [location.pathname]);
  const navCls = ({ isActive }: { isActive: boolean }) =>
    `lf-link text-[13px] font-semibold transition-colors duration-150 ${isActive ? "text-ink" : "text-ink/70 hover:text-ink"} ${isActive ? "bg-[length:100%_0.35em]" : ""}`;
  return (
    <header className="fixed inset-x-0 top-0 z-50 border-b border-ink/10 bg-white/85 backdrop-blur-xl" data-testid="site-header">
      <div className="mx-auto flex h-[68px] max-w-[1500px] items-center justify-between gap-4 px-[4vw]">
        <Link to="/" aria-label="LumioFlow home" data-testid="public-home-link"><Wordmark byline /></Link>
        <nav className="hidden items-center gap-8 md:flex" aria-label="Main">
          {NAV.map((n) => <NavLink key={n.to} to={n.to} className={navCls} data-testid={`public-nav-${n.id}`}>{n.label}</NavLink>)}
        </nav>
        <div className="flex items-center gap-2">
          {me ? (
            <Link to="/dashboard" className="hidden border border-ink bg-ink px-4 py-2.5 text-[13px] font-bold text-lime transition-colors duration-150 hover:bg-violet hover:text-white sm:inline-flex" data-testid="public-open-workspace">Open workspace</Link>
          ) : (
            <>
              <Link to="/login" className="hidden px-3 py-2.5 text-[13px] font-semibold hover:text-violet sm:inline-flex" data-testid="landing-login-link">Log in</Link>
              <Link to="/register" className="inline-flex items-center gap-2 whitespace-nowrap border border-ink px-3 py-2.5 text-[13px] font-bold transition-colors duration-150 hover:bg-ink hover:text-lime sm:px-4" data-testid="landing-register-link">
                Try free <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </>
          )}
          <button type="button" className="p-2 md:hidden" aria-expanded={open} aria-label="Toggle menu" onClick={() => setOpen((v) => !v)} data-testid="public-menu-button">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>
      {open ? (
        <nav className="flex flex-col gap-5 border-t border-ink/10 bg-white px-[6vw] py-6 md:hidden" data-testid="public-mobile-nav">
          {NAV.map((n) => <NavLink key={n.to} to={n.to} className="font-display text-3xl">{n.label}</NavLink>)}
          <NavLink to={me ? "/dashboard" : "/login"} className="font-display text-3xl text-violet">{me ? "Workspace" : "Log in"}</NavLink>
        </nav>
      ) : null}
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="bg-ink text-white" data-testid="site-footer">
      <div className="mx-auto grid max-w-[1500px] gap-12 px-[5vw] pb-10 pt-20 lg:grid-cols-[1.3fr_1fr]">
        <div>
          <p className="font-display text-[clamp(44px,6vw,92px)] leading-[0.82]">
            No perfect plans.<br /><span className="text-lime">All progress counts.</span>
          </p>
          <p className="mt-6 max-w-md text-[15px] leading-relaxed text-white/65">{KURIQ_LINE}</p>
        </div>
        <div className="flex flex-col justify-between gap-10">
          <nav className="grid grid-cols-2 gap-3 text-sm font-semibold text-white/80" aria-label="Footer">
            <Link to="/features" className="hover:text-lime">Features</Link>
            <Link to="/how-it-works" className="hover:text-lime">How it works</Link>
            <Link to="/pricing" className="hover:text-lime">Pricing</Link>
            <Link to="/#about" className="hover:text-lime">About</Link>
            <Link to="/login" className="hover:text-lime">Log in</Link>
            <a href="mailto:support@lumioflow.io" className="hover:text-lime" data-testid="footer-support-link">Support</a>
          </nav>
          <div className="border-t border-white/15 pt-6" data-testid="footer-kuriq">
            <p className="kicker text-white/45">A product of</p>
            <img src="/brand/kuriq-logo-on-black.png" alt="Kuriq Technologies" className="mt-3 h-auto w-[180px]" draggable={false} />
            <p className="mt-4 text-xs text-white/50">LumioFlow is built by Kuriq Technologies. © {new Date().getFullYear()} Kuriq Technologies. All rights reserved.</p>
          </div>
        </div>
      </div>
      <div className="overflow-hidden border-t border-white/10 py-3" aria-hidden="true">
        <div className="font-display flex w-max animate-lf-marquee whitespace-nowrap text-[15px] tracking-[0.04em] text-white/35">
          {Array.from({ length: 2 }).map((_, k) => (
            <span key={k} className="pr-8">LUMIOFLOW — BY KURIQ TECHNOLOGIES <span className="mx-4 text-lime">*</span> FROM IDEA TO SHIP IT <span className="mx-4 text-lime">*</span> YOUR AI CO-FOUNDER <span className="mx-4 text-lime">*</span> LUMIOFLOW — BY KURIQ TECHNOLOGIES <span className="mx-4 text-lime">*</span> FROM IDEA TO SHIP IT <span className="mx-4 text-lime">*</span></span>
          ))}
        </div>
      </div>
    </footer>
  );
}

export function SiteLayout({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <div className="min-h-svh overflow-x-clip bg-white font-sans text-ink" data-testid={testId}>
      <SiteHeader />
      <main className="pt-[68px]">{children}</main>
      <SiteFooter />
    </div>
  );
}

/** Scroll-triggered reveal; static when the user prefers reduced motion. */
export function Reveal({ children, delay = 0, y = 40, className = "" }: { children: ReactNode; delay?: number; y?: number; className?: string }) {
  const reduce = useReducedMotion();
  if (reduce) return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} initial={{ opacity: 0, y }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-12% 0px" }}
      transition={{ duration: 0.75, delay, ease: [0.2, 0.7, 0.1, 1] }}>
      {children}
    </motion.div>
  );
}

/** Big headline lines that slide up out of a mask, one after another. The in-view trigger sits on
 *  the (unclipped) wrapper so the observer never watches a fully-masked element. */
export function LineReveal({ lines, className = "", delay = 0 }: { lines: ReactNode[]; className?: string; delay?: number }) {
  const reduce = useReducedMotion();
  if (reduce) return <span className={className}>{lines.map((l, i) => <span key={i} className="block">{l}</span>)}</span>;
  return (
    <motion.span className={`block ${className}`} initial="hidden" whileInView="show" viewport={{ once: true, amount: 0.2 }}
      variants={{ hidden: {}, show: { transition: { staggerChildren: 0.09, delayChildren: delay } } }}>
      {lines.map((line, i) => (
        <span key={i} className="block overflow-hidden pb-[0.06em]">
          <motion.span className="block" variants={{ hidden: { y: "105%" }, show: { y: "0%", transition: { duration: 0.8, ease: [0.2, 0.75, 0.1, 1] } } }}>
            {line}
          </motion.span>
        </span>
      ))}
    </motion.span>
  );
}

export function Mark({ children, color, delay, line = false }: { children: ReactNode; color?: string; delay?: string; line?: boolean }) {
  return (
    <span className={`lf-mark ${line ? "lf-mark-line" : ""}`} style={{ ["--mark" as string]: color, ["--mark-delay" as string]: delay }}>
      {children}
    </span>
  );
}

export function TrialCTA({ tone = "light", testId = "trial-cta" }: { tone?: "light" | "dark" | "lime"; testId?: string }) {
  const box = tone === "dark" ? "bg-ink text-white" : tone === "lime" ? "bg-lime text-ink" : "bg-white text-ink";
  const btn = tone === "dark" ? "bg-lime text-ink hover:bg-white" : "bg-ink text-lime hover:bg-violet hover:text-white";
  return (
    <div className={`relative inline-flex flex-col gap-4 border-2 border-ink p-5 shadow-[8px_8px_0_#6B3CFF] sm:flex-row sm:items-center sm:gap-6 ${box}`} data-testid={testId}>
      <div>
        <p className="font-display text-[22px] leading-none sm:text-[26px]">Try LumioFlow — 30 days free</p>
        <p className={`mt-2 text-sm ${tone === "dark" ? "text-white/70" : "text-ink/70"}`}>Full access. No card required. Your data stays yours.</p>
      </div>
      <Link to="/register" className={`group inline-flex shrink-0 items-center justify-center gap-3 px-5 py-3.5 text-sm font-bold transition-colors duration-200 ${btn}`} data-testid={`${testId}-button`}>
        Start free trial <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
      </Link>
    </div>
  );
}

export function Marquee({ items, className = "" }: { items: string[]; className?: string }) {
  const row = items.map((t) => (
    <span key={t} className="inline-flex items-center">{t}<span className="mx-5 text-violet">→</span></span>
  ));
  return (
    <div className={`overflow-hidden whitespace-nowrap border-y-2 border-ink py-3 ${className}`} aria-hidden="true">
      <div className="font-display flex w-max animate-lf-marquee text-[17px] tracking-[0.04em]">
        <span className="flex pr-5">{row}</span><span className="flex pr-5">{row}</span>
      </div>
    </div>
  );
}
