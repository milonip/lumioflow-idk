// Password reset — step 1: request a reset link. The token is only ever delivered by
// email (never shown in the browser); if email isn't configured the backend says so.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import type { MessageOut } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthError, AuthShell } from "@/pages/Login";
import { errorFrom } from "@/lib/errors";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<MessageOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const request = useMutation({
    mutationFn: () => apiPost<MessageOut>("/auth/forgot", { email: email.trim() }),
    onSuccess: (data) => {
      setResult(data);
      toast.info("Request received");
    },
    onError: (e) => setError(errorFrom(e)),
  });

  return (
    <AuthShell mood="confused" quote="Locked out? It happens.">
      <h1 className="font-display text-[40px] leading-[0.85] text-ink">Reset password</h1>
      <p className="mt-3 text-sm text-ink/70">Enter your email and we'll send you a secure reset link.</p>

      {result ? (
        <div className="mt-6 flex flex-col gap-4" data-testid="forgot-result">
          <div className="border-2 border-ink bg-white p-4">
            <p className="text-sm font-medium text-ink" data-testid="forgot-result-message">{result.message}</p>
            <p className="mt-2 text-xs text-ink/60">The link works once and expires in 30 minutes. Check your spam folder if it doesn't arrive.</p>
          </div>
          <Button size="lg" onClick={() => navigate("/login")} data-testid="forgot-continue-button">
            Back to login
          </Button>
        </div>
      ) : (
        <form
          className="mt-6 flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            request.mutate();
          }}
          data-testid="forgot-form"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="forgot-email">Email</Label>
            <Input
              id="forgot-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              data-testid="forgot-email-input"
            />
          </div>
          <AuthError message={error} />
          <Button type="submit" size="lg" disabled={request.isPending} data-testid="forgot-submit-button">
            {request.isPending ? "Sending…" : "Email me a reset link"}
          </Button>
        </form>
      )}
      <p className="mt-5 text-sm text-[#5C5862]">
        Remembered it?{" "}
        <Link to="/login" className="text-[#6B4CFF] hover:underline" data-testid="forgot-to-login-link">
          Back to login
        </Link>
      </p>
    </AuthShell>
  );
}
