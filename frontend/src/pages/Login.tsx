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
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function AuthShell({ children, mood, quote }: { children: ReactNode; mood: LumioMood; quote: string }) {
  return (
    <div className="grid min-h-svh bg-[#FAF8F5] lg:grid-cols-2" data-testid="auth-screen">
      <aside className="relative hidden flex-col justify-between bg-[#121214] p-10 lg:flex">
        <Link to="/" className="flex items-center gap-2" data-testid="auth-brand-link">
          <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-9 w-9 object-contain" />
          <span className="text-base font-bold tracking-tight text-white">LumioFlow</span>
        </Link>
        <div className="max-w-md">
          <Lumio mood={mood} size="lg" />
          <p className="mt-6 text-xl font-semibold leading-snug text-white">{quote}</p>
          <p className="mt-3 text-sm text-[#A8A4B2]">LumioFlow remembers your project, your research and your plan — so your AI co-founder never starts from zero.</p>
        </div>
        <p className="text-xs text-[#8A8494]">The AI Co-Founder & Founder Operating System</p>
      </aside>
      <main className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">{children}</div>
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

export function errorFrom(e: unknown): string {
  const apiError = e as { status?: number; body?: { detail?: string | { msg?: string }[] }; message?: string };
  const detail = apiError?.body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg.replace("Value error, ", "");
  return apiError?.message ?? "Something went wrong. Try again.";
}

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { data: me } = useMe();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (me) {
    return <Navigate to={me.onboarding_completed ? "/dashboard" : "/onboarding"} replace />;
  }

  const login = useMutation({
    mutationFn: () => apiPost<AuthOut>("/auth/login", { email, password }),
    onSuccess: (data) => {
      beginSession();
      toast.success(`Welcome back, ${data.user.name.split(" ")[0]}`);
      navigate((location.state as { from?: string } | null)?.from ?? "/dashboard", { replace: true });
    },
    onError: (e) => setError(errorFrom(e)),
  });

  return (
    <AuthShell mood="waving" quote="“Welcome back, founder. Ready to build today?”">
      <div className="mb-8 flex items-center gap-2 lg:hidden">
        <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-8 w-8 object-contain" />
        <span className="text-base font-bold tracking-tight text-[#121214]">LumioFlow</span>
      </div>
      <h1 className="text-2xl font-bold tracking-tight text-[#121214]">Log in</h1>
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
