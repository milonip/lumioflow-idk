// Registration — split auth layout, sibling of Login.
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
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
import { AuthShell, AuthError } from "@/pages/Login";
import { errorFrom } from "@/lib/errors";

export default function Register() {
  const navigate = useNavigate();
  const { data: me } = useMe();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const register = useMutation({
    mutationFn: () => apiPost<AuthOut>("/auth/register", { name: name.trim(), email: email.trim(), password }),
    onSuccess: (data) => {
      beginSession();
      toast.success(`Welcome aboard, ${data.user.name.split(" ")[0]}! Your 30-day free trial has started.`);
      navigate("/onboarding", { replace: true });
    },
    onError: (e) => setError(errorFrom(e)),
  });

  if (me) return <Navigate to={me.onboarding_completed ? "/dashboard" : "/onboarding"} replace />;

  return (
    <AuthShell mood="excited" quote="“Every big company started as an idea someone took seriously.”">
      <div className="mb-8 flex items-center gap-2 lg:hidden">
        <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-8 w-8 object-contain" />
        <span className="text-base font-bold tracking-tight text-[#121214]">LumioFlow</span>
      </div>
      <h1 className="text-2xl font-bold tracking-tight text-[#121214]">Create your workspace</h1>
      <p className="mt-1 text-sm text-[#5C5862]">Two minutes of setup — then Lumio takes it from there.</p>
      <form
        className="mt-6 flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          setError(null);
          if (password.length < 8) {
            setError("Password must be at least 8 characters.");
            return;
          }
          register.mutate();
        }}
        data-testid="register-form"
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="register-name">Your name</Label>
          <Input
            id="register-name"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Priya Sharma"
            autoComplete="name"
            data-testid="register-name-input"
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="register-email">Email</Label>
          <Input
            id="register-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
            data-testid="register-email-input"
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="register-password">Password</Label>
          <Input
            id="register-password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
            autoComplete="new-password"
            data-testid="register-password-input"
          />
        </div>
        <AuthError message={error} />
        <Button type="submit" size="lg" disabled={register.isPending} data-testid="register-submit-button">
          {register.isPending ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-5 text-sm text-[#5C5862]">
        Already building?{" "}
        <Link to="/login" className="text-[#6B4CFF] hover:underline" data-testid="register-to-login-link">
          Log in
        </Link>
      </p>
      <p className="mt-6 flex items-center gap-2 text-xs text-[#8A8494]">
        <Lumio mood="heroPoint" size="xs" /> Your workspace is private to your account — project data is isolated per user.
      </p>
    </AuthShell>
  );
}
