// Password reset — step 1: request a token. Email delivery is not configured in
// this environment, so the backend returns the token and the UI says so honestly.
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import type { MessageOut } from "@/types";
import Lumio from "@/components/Lumio";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthError, AuthShell, errorFrom } from "@/pages/Login";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<MessageOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const request = useMutation({
    mutationFn: () => apiPost<MessageOut>("/auth/forgot", { email: email.trim() }),
    onSuccess: (data) => {
      setResult(data);
      if (data.reset_token) toast.info("Reset token generated below.");
    },
    onError: (e) => setError(errorFrom(e)),
  });

  return (
    <AuthShell mood="confused" quote="“Locked out? Happens to the best of builders.”">
      <h1 className="text-2xl font-bold tracking-tight text-[#121214]">Reset your password</h1>
      <p className="mt-1 text-sm text-[#5C5862]">Enter your email and we'll generate a reset token.</p>

      {result ? (
        <div className="mt-6 flex flex-col gap-4" data-testid="forgot-result">
          <div className="rounded-xl border border-[#E8E4DD] bg-white p-4">
            <p className="text-sm font-medium text-[#121214]">{result.message}</p>
            {result.reset_token ? (
              <>
                <p className="mt-2 text-xs text-[#8A8494]">
                  Email delivery is not configured in this environment, so here is your one-time token (valid for 30
                  minutes):
                </p>
                <code
                  className="mt-2 block break-all rounded-lg bg-[#F4F0EB] p-3 font-mono text-xs text-[#121214]"
                  data-testid="forgot-reset-token"
                >
                  {result.reset_token}
                </code>
              </>
            ) : null}
          </div>
          <Button
            size="lg"
            onClick={() =>
              result.reset_token
                ? navigate(`/reset-password?token=${encodeURIComponent(result.reset_token)}`)
                : navigate("/login")
            }
            data-testid="forgot-continue-button"
          >
            {result.reset_token ? "Continue to set a new password" : "Back to login"}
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
            {request.isPending ? "Generating…" : "Generate reset token"}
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
