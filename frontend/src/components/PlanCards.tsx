// Plan cards + Razorpay checkout. Prices come only from GET /api/billing/plans.
// Success is never assumed from the browser: the handler posts to /billing/verify,
// which checks the signature and confirms with Razorpay before granting access.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Check } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import type { BillingStatus, CheckoutOut, Plan } from "@/types";
import { Button } from "@/components/ui/button";
import { SkeletonBlock } from "@/components/shared";
import { errorFrom } from "@/lib/errors";

interface RazorpayResponse {
  razorpay_payment_id: string;
  razorpay_signature: string;
  razorpay_order_id?: string;
  razorpay_subscription_id?: string;
}
interface RazorpayFailure { error?: { description?: string; reason?: string } }
type RazorpayCtor = new (options: Record<string, unknown>) => { open: () => void; on: (e: string, cb: (r: RazorpayFailure) => void) => void };

function loadRazorpay(): Promise<RazorpayCtor> {
  const w = window as unknown as { Razorpay?: RazorpayCtor };
  if (w.Razorpay) return Promise.resolve(w.Razorpay);
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => (w.Razorpay ? resolve(w.Razorpay) : reject(new Error("Checkout failed to load")));
    s.onerror = () => reject(new Error("Checkout failed to load"));
    document.body.appendChild(s);
  });
}

export const inr = (n: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n);

export function usePlans() {
  return useQuery({ queryKey: ["plans"], queryFn: () => apiGet<Plan[]>("/billing/plans"), staleTime: 5 * 60_000 });
}

export default function PlanCards({ mode, currentPlan }: { mode: "public" | "billing"; currentPlan?: string }) {
  const plans = usePlans();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const verify = useMutation({
    mutationFn: (r: RazorpayResponse) => apiPost<BillingStatus>("/billing/verify", r),
    onSuccess: (status) => {
      queryClient.setQueryData(["billing"], status);
      toast.success("Payment verified — your plan is active.");
      navigate("/dashboard");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  const checkout = useMutation({
    mutationFn: (planId: string) => apiPost<CheckoutOut>("/billing/checkout", { plan_id: planId }),
    onSuccess: async (c) => {
      try {
        const Razorpay = await loadRazorpay();
        const rzp = new Razorpay({
          key: c.key_id,
          name: "LumioFlow",
          description: c.plan_id,
          ...(c.subscription_id ? { subscription_id: c.subscription_id } : { order_id: c.order_id, amount: c.amount_paise, currency: "INR" }),
          prefill: { name: c.name, email: c.email },
          theme: { color: "#121214" },
          handler: (resp: RazorpayResponse) => verify.mutate(resp),
          modal: {
            ondismiss: () => {
              toast.info("Checkout closed — no payment was taken.");
              void apiPost<BillingStatus>("/billing/failed", {
                razorpay_order_id: c.order_id, razorpay_subscription_id: c.subscription_id, reason: "cancelled_by_user",
              }).then((st) => queryClient.setQueryData(["billing"], st)).catch(() => undefined);
            },
          },
        });
        rzp.on("payment.failed", (r) => {
          toast.error("Payment failed. You haven't been charged — please try again.");
          void apiPost<BillingStatus>("/billing/failed", {
            razorpay_order_id: c.order_id, razorpay_subscription_id: c.subscription_id,
            reason: r.error?.description ?? r.error?.reason ?? "",
          }).then((st) => queryClient.setQueryData(["billing"], st)).catch(() => undefined);
        });
        rzp.open();
      } catch (e) {
        toast.error(errorFrom(e));
      }
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  if (plans.isLoading) return <SkeletonBlock className="h-72" />;
  if (plans.isError) return <p className="text-sm text-[#B42318]">Couldn't load plans. Please refresh.</p>;

  return (
    <div className="grid border-2 border-[#0B0B0B] sm:grid-cols-2 lg:grid-cols-4" data-testid="plan-cards">
      {(plans.data ?? []).map((p) => {
        const current = currentPlan === p.id;
        return (
          <div key={p.id} className={`flex flex-col border-b-2 border-[#0B0B0B] p-6 transition-colors duration-200 last:border-b-0 sm:border-r-2 sm:[&:nth-child(2n)]:border-r-0 lg:border-b-0 lg:[&:nth-child(2n)]:border-r-2 lg:last:border-r-0 ${p.id === "pro" ? "bg-[#E5FF00]" : "bg-white hover:bg-[#F7F7F4]"}`} data-testid={`plan-card-${p.id}`}>
            <div className="flex items-center justify-between">
              <h3 className="font-display text-2xl leading-none text-[#0B0B0B]">{p.name}</h3>
              {p.kind === "one_time" ? <span className="bg-[#6B3CFF] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">One-time</span> : p.id === "pro" ? <span className="bg-[#0B0B0B] px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#E5FF00]">Recommended</span> : null}
            </div>
            <p className="font-display-narrow mt-5 text-[34px] leading-none text-[#0B0B0B]" data-testid={`plan-price-${p.id}`}>
              {inr(p.price_inr)}
              <span className="ml-1 text-xs font-medium text-[#8A8494]">{p.billing === "monthly" ? "/month" : "one-time"}</span>
            </p>
            <p className="mt-2 text-xs leading-relaxed text-[#5C5862]">
              {p.description}
              {p.access_days ? ` Includes ${p.access_days} days of access.` : ""}
            </p>
            <ul className="mt-4 flex flex-1 flex-col gap-1.5 text-xs text-[#121214]">
              {p.features.map((f) => (
                <li key={f} className="flex gap-2"><Check className="mt-0.5 h-3 w-3 shrink-0 text-[#6B4CFF]" />{f}</li>
              ))}
            </ul>
            {mode === "public" ? (
              <Button className="mt-5" variant={p.id === "pro" ? "default" : "outline"} onClick={() => navigate("/register")} data-testid={`plan-cta-${p.id}`}>
                Start 30-day free trial
              </Button>
            ) : (
              <Button
                className="mt-5"
                variant={p.id === "pro" ? "default" : "outline"}
                disabled={!p.purchasable || current || checkout.isPending || verify.isPending}
                onClick={() => checkout.mutate(p.id)}
                data-testid={`plan-buy-${p.id}`}
              >
                {current ? "Current plan" : !p.purchasable ? "Payments coming soon" : verify.isPending ? "Verifying…" : p.kind === "one_time" ? "Buy once" : "Subscribe"}
              </Button>
            )}
          </div>
        );
      })}
    </div>
  );
}
