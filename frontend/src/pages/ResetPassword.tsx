// Password reset — step 2: consume the token, set a new password.
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { apiPost } from "@/lib/api";
import type { MessageOut } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthError, AuthShell } from "@/pages/Login";
import { errorFrom } from "@/lib/errors";

export default function ResetPassword() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const reset = useMutation({
    mutationFn: () => apiPost<MessageOut>("/auth/reset", { token: token.trim(), password }),
    onSuccess: () => {
      toast.success("Password updated — log in with your new password.");
      navigate("/login", { replace: true });
    },
    onError: (e) => setError(errorFrom(e)),
  });

  return (
    <AuthShell mood="building" quote="“New password, fresh start.”">
      <h1 className="text-2xl font-bold tracking-tight text-[#121214]">Set a new password</h1>
      <p className="mt-1 text-sm text-[#5C5862]">Paste your reset token and choose a new password.</p>
      <form
        className="mt-6 flex flex-col gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          setError(null);
          if (password.length < 8) {
            setError("Password must be at least 8 characters.");
            return;
          }
          reset.mutate();
        }}
        data-testid="reset-form"
      >
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reset-token">Reset token</Label>
          <Input
            id="reset-token"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste the token from the previous step"
            className="font-mono text-xs"
            data-testid="reset-token-input"
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="reset-password">New password</Label>
          <Input
            id="reset-password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
            autoComplete="new-password"
            data-testid="reset-password-input"
          />
        </div>
        <AuthError message={error} />
        <Button type="submit" size="lg" disabled={reset.isPending} data-testid="reset-submit-button">
          {reset.isPending ? "Updating…" : "Update password"}
        </Button>
      </form>
      <p className="mt-5 text-sm text-[#5C5862]">
        <Link to="/forgot-password" className="text-[#6B4CFF] hover:underline" data-testid="reset-to-forgot-link">
          Need a new token?
        </Link>
      </p>
    </AuthShell>
  );
}
