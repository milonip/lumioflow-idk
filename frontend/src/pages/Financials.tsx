// Financials: user-entered assumptions → server-computed projections (real formulas).
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus, Trash2 } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiGet, apiPut } from "@/lib/api";
import type { Currency, FinancialAssumptions, LineItem, Projections } from "@/types";
import { useDash } from "@/components/DashboardLayout";
import { NoProject, PageHeader, SectionCard, SkeletonBlock, StatCard, formatMoney } from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { errorFrom } from "@/lib/errors";

type Scenario = "pessimistic" | "base" | "optimistic";

function NumField({
  label,
  value,
  onChange,
  testId,
  hint,
  step = "any",
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  testId: string;
  hint?: string;
  step?: string;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label className="text-xs">{label}</Label>
      <Input
        type="number"
        min={0}
        step={step}
        value={Number.isFinite(value) ? value : 0}
        onChange={(e) => onChange(Math.max(0, Number(e.target.value) || 0))}
        className="font-mono"
        data-testid={testId}
      />
      {hint ? <p className="text-[11px] text-[#8A8494]">{hint}</p> : null}
    </div>
  );
}

function LineItems({
  title,
  items,
  onChange,
  withMonth,
  testPrefix,
}: {
  title: string;
  items: LineItem[];
  onChange: (items: LineItem[]) => void;
  withMonth?: boolean;
  testPrefix: string;
}) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-[0.08em] text-[#8A8494]">{title}</p>
        <Button
          variant="ghost"
          size="xs"
          onClick={() => onChange([...items, { id: crypto.randomUUID(), name: "", amount: 0, month: 0 }])}
          data-testid={`${testPrefix}-add`}
        >
          <Plus className="h-3 w-3" /> Add
        </Button>
      </div>
      {items.map((it, i) => (
        <div key={it.id} className="flex gap-2">
          <Input
            value={it.name}
            onChange={(e) => onChange(items.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))}
            placeholder="Item"
            className="flex-1"
            data-testid={`${testPrefix}-name-${i}`}
          />
          <Input
            type="number"
            min={0}
            value={it.amount}
            onChange={(e) => onChange(items.map((x, j) => (j === i ? { ...x, amount: Math.max(0, Number(e.target.value) || 0) } : x)))}
            className="w-28 font-mono"
            data-testid={`${testPrefix}-amount-${i}`}
          />
          {withMonth ? (
            <Input
              type="number"
              min={0}
              max={36}
              title="Spend in month (0 = before launch, paid in month 1)"
              value={it.month}
              onChange={(e) => onChange(items.map((x, j) => (j === i ? { ...x, month: Math.min(36, Math.max(0, Number(e.target.value) || 0)) } : x)))}
              className="w-16 font-mono"
              data-testid={`${testPrefix}-month-${i}`}
            />
          ) : null}
          <Button variant="ghost" size="icon-sm" onClick={() => onChange(items.filter((_, j) => j !== i))} data-testid={`${testPrefix}-remove-${i}`}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ))}
      {withMonth ? <p className="text-[11px] text-[#8A8494]">Last column: month the cost is paid (0 = upfront, charged in month 1).</p> : null}
    </div>
  );
}

export default function Financials() {
  const { activeProject } = useDash();
  const projectId = activeProject?.id;
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<FinancialAssumptions | null>(null);
  const [scenario, setScenario] = useState<Scenario>("base");
  const [dirty, setDirty] = useState(false);

  const assumptions = useQuery({
    queryKey: ["fin-assumptions", projectId],
    queryFn: () => apiGet<FinancialAssumptions>(`/financials/${projectId}/assumptions`),
    enabled: !!projectId,
  });
  const projections = useQuery({
    queryKey: ["fin-projections", projectId, scenario],
    queryFn: () => apiGet<Projections>(`/financials/${projectId}/projections?scenario=${scenario}`),
    enabled: !!projectId,
  });

  useEffect(() => {
    if (assumptions.data) {
      setDraft(structuredClone(assumptions.data));
      setDirty(false);
    }
  }, [assumptions.data]);

  const save = useMutation({
    mutationFn: () => {
      const { project_id: _p, updated_at: _u, ...body } = draft!;
      return apiPut<FinancialAssumptions>(`/financials/${projectId}/assumptions`, body);
    },
    onSuccess: () => {
      setDirty(false);
      queryClient.invalidateQueries({ queryKey: ["fin-assumptions", projectId] });
      queryClient.invalidateQueries({ queryKey: ["fin-projections", projectId] });
      queryClient.invalidateQueries({ queryKey: ["summary", projectId] });
      toast.success("Assumptions saved — projections recalculated");
    },
    onError: (e) => toast.error(errorFrom(e)),
  });

  if (!projectId) return <NoProject />;
  if (assumptions.isLoading || !draft) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Financials" />
        <SkeletonBlock className="h-96" />
      </div>
    );
  }

  const set = (fn: (d: FinancialAssumptions) => void) => {
    setDraft((d) => {
      if (!d) return d;
      const next = structuredClone(d);
      fn(next);
      return next;
    });
    setDirty(true);
  };

  const p = projections.data;
  const cur = draft.currency;
  const money = (v: number | null | undefined) => (v === null || v === undefined ? "—" : formatMoney(v, cur));
  const ue = p?.unit_economics ?? {};

  return (
    <div className="flex flex-col gap-6" data-testid="financials-page">
      <PageHeader
        title="Financials"
        description="Enter your own assumptions. Every number below is calculated with standard formulas from those inputs — estimates, not forecasts, and never AI-generated."
      >
        <Button onClick={() => save.mutate()} disabled={!dirty || save.isPending} data-testid="financials-save-button">
          {save.isPending ? "Calculating…" : dirty ? "Save & recalculate" : "Saved"}
        </Button>
      </PageHeader>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Inputs */}
        <div className="flex flex-col gap-6 lg:col-span-5">
          <SectionCard title="Basics">
            <div className="grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1.5">
                <Label className="text-xs">Currency</Label>
                <Select value={cur} onValueChange={(v) => set((d) => (d.currency = v as Currency))}>
                  <SelectTrigger data-testid="financials-currency-select">
                    <SelectValue>{cur}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {(["INR", "USD", "EUR", "GBP"] as Currency[]).map((c) => (
                      <SelectItem key={c} value={c}>{c}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <NumField label="Horizon (months)" value={draft.horizon_months} step="1" onChange={(v) => set((d) => (d.horizon_months = Math.min(36, Math.max(1, Math.round(v)))))} testId="financials-horizon-input" />
              <NumField label="Starting cash" value={draft.starting_cash} onChange={(v) => set((d) => (d.starting_cash = v))} testId="financials-cash-input" />
              <NumField label="Customer acquisition cost (CAC)" value={draft.cac} onChange={(v) => set((d) => (d.cac = v))} testId="financials-cac-input" />
            </div>
          </SectionCard>

          <SectionCard title="Revenue & pricing">
            <div className="grid grid-cols-2 gap-3">
              <NumField label="Price per customer / month" value={draft.revenue.price} onChange={(v) => set((d) => (d.revenue.price = v))} testId="financials-price-input" />
              <NumField label="Variable cost / customer / month" value={draft.variable_cost_per_customer} onChange={(v) => set((d) => (d.variable_cost_per_customer = v))} testId="financials-varcost-input" />
              <NumField label="Customers today" value={draft.revenue.active_customers} onChange={(v) => set((d) => (d.revenue.active_customers = v))} testId="financials-customers-input" />
              <NumField label="New customers / month" value={draft.revenue.new_customers_per_month} onChange={(v) => set((d) => (d.revenue.new_customers_per_month = v))} testId="financials-growth-input" />
              <NumField label="Monthly churn (%)" value={draft.revenue.churn_pct} onChange={(v) => set((d) => (d.revenue.churn_pct = Math.min(100, v)))} testId="financials-churn-input" />
              <div />
              <NumField label="One-time sales / month (units)" value={draft.revenue.one_time_units} onChange={(v) => set((d) => (d.revenue.one_time_units = v))} testId="financials-onetime-units-input" />
              <NumField label="One-time price per unit" value={draft.revenue.one_time_price} onChange={(v) => set((d) => (d.revenue.one_time_price = v))} testId="financials-onetime-price-input" />
            </div>
          </SectionCard>

          <SectionCard title="Costs">
            <div className="flex flex-col gap-5">
              <LineItems title="Startup costs" withMonth items={draft.startup_costs} onChange={(items) => set((d) => (d.startup_costs = items))} testPrefix="startup-cost" />
              <LineItems title="Fixed monthly expenses" items={draft.monthly_expenses} onChange={(items) => set((d) => (d.monthly_expenses = items))} testPrefix="monthly-expense" />
            </div>
          </SectionCard>
        </div>

        {/* Outputs */}
        <div className="flex flex-col gap-6 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Tabs value={scenario} onValueChange={(v) => setScenario(v as Scenario)}>
              <TabsList>
                <TabsTrigger value="pessimistic" data-testid="scenario-pessimistic">Pessimistic (−30%)</TabsTrigger>
                <TabsTrigger value="base" data-testid="scenario-base">Base</TabsTrigger>
                <TabsTrigger value="optimistic" data-testid="scenario-optimistic">Optimistic (+30%)</TabsTrigger>
              </TabsList>
            </Tabs>
            {dirty ? <span className="text-xs font-medium text-[#92400E]">Unsaved changes — save to recalculate</span> : null}
          </div>

          {!p ? (
            <SkeletonBlock className="h-80" />
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 xl:grid-cols-4" data-testid="financials-kpis">
                <StatCard label={`Revenue (${p.horizon_months}m)`} value={money(p.totals.revenue)} tone="lime" />
                <StatCard label={`Expenses (${p.horizon_months}m)`} value={money(p.totals.expenses)} />
                <StatCard
                  label="Profit break-even"
                  value={p.breakeven.profit_month ? `Month ${p.breakeven.profit_month}` : "Not reached"}
                  tone={p.breakeven.profit_month ? "purple" : "danger"}
                />
                <StatCard label="Ending cash" value={money(p.totals.ending_cash)} tone={p.totals.ending_cash < 0 ? "danger" : "default"} />
              </div>

              <SectionCard title="Revenue vs expenses" testId="financials-chart">
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={p.months}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFEAE2" vertical={false} />
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#8A8494" }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "#8A8494" }} axisLine={false} tickLine={false} width={60} />
                      <Tooltip formatter={(value: number) => money(value)} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="revenue" name="Revenue" fill="#121214" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="expenses" name="Expenses" fill="#D5CFC5" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </SectionCard>

              <SectionCard title="Cumulative cash flow">
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={p.months}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFEAE2" vertical={false} />
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#8A8494" }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "#8A8494" }} axisLine={false} tickLine={false} width={60} />
                      <Tooltip formatter={(value: number) => money(value)} />
                      <Area type="monotone" dataKey="cumulative_cash" name="Cash" stroke="#6B4CFF" fill="#6B4CFF" fillOpacity={0.12} strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </SectionCard>

              <div className="grid gap-6 md:grid-cols-2">
                <SectionCard title="Unit economics" testId="financials-unit-economics">
                  <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
                    <dt className="text-[#5C5862]">Gross margin / customer</dt>
                    <dd className="text-right font-mono">{money(ue.gross_margin_per_customer as number)}</dd>
                    <dt className="text-[#5C5862]">Gross margin %</dt>
                    <dd className="text-right font-mono">{ue.gross_margin_pct ?? "—"}{ue.gross_margin_pct !== null ? "%" : ""}</dd>
                    <dt className="text-[#5C5862]">Est. lifetime</dt>
                    <dd className="text-right font-mono">{ue.estimated_lifetime_months ? `${ue.estimated_lifetime_months} mo` : "—"}</dd>
                    <dt className="text-[#5C5862]">LTV</dt>
                    <dd className="text-right font-mono" data-testid="financials-ltv">{money(ue.ltv as number | null)}</dd>
                    <dt className="text-[#5C5862]">LTV : CAC</dt>
                    <dd className="text-right font-mono" data-testid="financials-ltv-cac">{ue.ltv_to_cac ?? "—"}</dd>
                    <dt className="text-[#5C5862]">CAC payback</dt>
                    <dd className="text-right font-mono">{ue.cac_payback_months ? `${ue.cac_payback_months} mo` : "—"}</dd>
                  </dl>
                  <p className="mt-3 text-[11px] leading-relaxed text-[#8A8494]">{String(ue.note ?? "")}</p>
                </SectionCard>
                <SectionCard title="Key insights" testId="financials-insights">
                  <ul className="flex flex-col gap-2 text-sm">
                    {p.insights.map((t) => (
                      <li key={t} className="flex gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#121214]" />
                        <span className="text-[#121214]">{t}</span>
                      </li>
                    ))}
                  </ul>
                </SectionCard>
              </div>

              <SectionCard title="Monthly profit & loss" testId="financials-table">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[36rem] text-right text-xs">
                    <thead>
                      <tr className="border-b border-[#E8E4DD] text-[#8A8494]">
                        <th className="py-2 text-left font-semibold">Month</th>
                        <th className="py-2 font-semibold">Customers</th>
                        <th className="py-2 font-semibold">Revenue</th>
                        <th className="py-2 font-semibold">Expenses</th>
                        <th className="py-2 font-semibold">Profit</th>
                        <th className="py-2 font-semibold">Cash</th>
                      </tr>
                    </thead>
                    <tbody className="font-mono">
                      {p.months.map((m) => (
                        <tr key={m.month} className="border-b border-[#E8E4DD]/60">
                          <td className="py-1.5 text-left font-sans">{m.label}</td>
                          <td className="py-1.5">{m.customers.toLocaleString()}</td>
                          <td className="py-1.5">{money(m.revenue)}</td>
                          <td className="py-1.5">{money(m.expenses)}</td>
                          <td className={`py-1.5 ${m.profit < 0 ? "text-[#B42318]" : "text-[#065F46]"}`}>{money(m.profit)}</td>
                          <td className={`py-1.5 ${m.cumulative_cash < 0 ? "text-[#B42318]" : ""}`}>{money(m.cumulative_cash)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-3 text-[11px] text-[#8A8494]">
                  Formulas: customers(m) = customers(m−1) × (1 − churn) + new; revenue = customers × price + one-time units × unit price;
                  expenses = fixed + customers × variable cost + startup costs scheduled that month. Scenarios scale new customers and one-time units by ±30%.
                </p>
              </SectionCard>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
