// Auth screens: split layout — dark founder-story panel + form card.
import { useState } from "react";
import type { ReactNode } from "react";
import type { LumioMood } from "@/components/Lumio";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { beginSession } from "@/lib/session";
import type { AuthOut } from "@/types";
import Lumio from "@/components/Lumio";
import { Wordmark } from "@/components/site/Site";
import { errorFrom } from "@/lib/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function AuthShell({ children, mood, quote }: { children: ReactNode; mood: LumioMood; quote: string }) {
  return (
    <div className="grid min-h-svh bg-white font-sans lg:grid-cols-[1.05fr_.95fr]" data-testid="auth-screen">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-lime p-10 lg:flex xl:p-14">
        <Link to="/" aria-label="LumioFlow home" data-testid="auth-brand-link"><Wordmark byline /></Link>
        <div className="relative">
          <span className="absolute -top-6 right-6 animate-lf-spin text-[72px] leading-none text-violet" aria-hidden="true">✱</span>
          <Lumio mood={mood} size="xl" className="animate-lf-float" />
          <p className="font-display mt-8 max-w-[14ch] text-[clamp(40px,4.2vw,64px)] leading-[0.86]">{quote}</p>
          <p className="font-hand mt-4 -rotate-2 text-[22px]">your AI co-founder remembers everything.</p>
        </div>
        <p className="text-xs font-semibold text-ink/60" data-testid="auth-kuriq-line">LumioFlow — by Kuriq Technologies</p>
      </aside>
      <main className="flex flex-col p-6 sm:p-10">
        <div className="flex items-center justify-between lg:hidden">
          <Link to="/" aria-label="LumioFlow home"><Wordmark byline /></Link>
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-sm">{children}</div>
        </div>
        <p className="text-center text-[11px] text-ink/45 lg:hidden">LumioFlow — by Kuriq Technologies</p>
      </main>
    </div>
  );
}

export function AuthError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-lg border border-[#EF4444]/30 bg-[#FEECEC] px-3 py-2 text-xs font-medium text-[#B42318]" data-testid="auth-error">
      {message}
    </p>
  );
}


export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { data: me } = useMe();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const login = useMutation({
    mutationFn: () => apiPost<AuthOut>("/auth/login", { email, password }),
    onSuccess: (data) => {
      beginSession();
      toast.success(`Welcome back, ${data.user.name.split(" ")[0]}`);
      navigate((location.state as { from?: string } | null)?.from ?? "/dashboard", { replace: true });
    },
    onError: (e) => setError(errorFrom(e)),
  });

  if (me) return <Navigate to={me.onboarding_completed ? "/dashboard" : "/onboarding"} replace />;

  return (
    <AuthShell mood="waving" quote="Welcome back, founder.">
      <h1 className="font-display text-[44px] leading-[0.85] text-ink">Log in</h1>
      <p className="mt-1 text-sm text-[#5C5862]">Pick up exactly where you left off.</p>
      <form
        className="mt-6 flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          setError(null);
          login.mutate();
        }}
        data-testid="login-form"
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="login-email">Email</Label>
          <Input id="login-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" data-testid="login-email-input" />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="login-password">Password</Label>
          <Input id="login-password" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Your password" autoComplete="current-password" data-testid="login-password-input" />
        </div>
        <AuthError message={error} />
        <Button type="submit" size="lg" disabled={login.isPending} data-testid="login-submit-button">
          {login.isPending ? "Logging in…" : "Log in"}
        </Button>
      </form>
      <div className="mt-5 flex flex-col gap-1 text-sm text-[#5C5862]">
        <Link to="/register" className="text-[#6B4CFF] hover:underline" data-testid="login-to-register-link">
          New here? Create an account
        </Link>
        <Link to="/forgot-password" className="text-[#5C5862] hover:underline" data-testid="login-to-forgot-link">
          Forgot your password?
        </Link>
      </div>
    </AuthShell>
  );
}
