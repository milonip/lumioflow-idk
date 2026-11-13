import { Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { RequireAuth } from "@/lib/auth";
import DashboardLayout from "@/components/DashboardLayout";
import Landing from "@/pages/Landing";
import Login from "@/pages/Login";
import Register from "@/pages/Register";
import ForgotPassword from "@/pages/ForgotPassword";
import ResetPassword from "@/pages/ResetPassword";
import Onboarding from "@/pages/Onboarding";
import Dashboard from "@/pages/Dashboard";
import CoFounder from "@/pages/CoFounder";
import Discover from "@/pages/Discover";
import Validate from "@/pages/Validate";
import Strategy from "@/pages/Strategy";
import Financials from "@/pages/Financials";
import Brand from "@/pages/Brand";
import Launch from "@/pages/Launch";
import BusinessBrain from "@/pages/BusinessBrain";
import Settings from "@/pages/Settings";
import Billing from "@/pages/Billing";
import Admin from "@/pages/Admin";
import { FeaturesPage, HowItWorksPage, PricingPage } from "@/pages/Public";

// One <Route> per page in src/pages; BrowserRouter already wraps this in main.tsx.
export default function App() {
  return (
    <>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/features" element={<FeaturesPage />} />
        <Route path="/how-it-works" element={<HowItWorksPage />} />
        <Route path="/pricing" element={<PricingPage />} />
        <Route path="/billing" element={<RequireAuth requireOnboarding={false} requireAccess={false}><Billing /></RequireAuth>} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route
          path="/onboarding"
          element={
            <RequireAuth requireOnboarding={false}>
              <Onboarding />
            </RequireAuth>
          }
        />
        <Route
          path="/dashboard"
          element={
            <RequireAuth>
              <DashboardLayout />
            </RequireAuth>
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="cofounder" element={<CoFounder />} />
          <Route path="discover" element={<Discover />} />
          <Route path="validate" element={<Validate />} />
          <Route path="strategy" element={<Strategy />} />
          <Route path="financials" element={<Financials />} />
          <Route path="brand" element={<Brand />} />
          <Route path="launch" element={<Launch />} />
          <Route path="business-brain" element={<BusinessBrain />} />
          <Route path="settings" element={<Settings />} />
        </Route>
        <Route path="/admin" element={<RequireAuth requireOnboarding={false}><DashboardLayout /></RequireAuth>}>
          <Route index element={<Admin />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
      <Toaster richColors position="bottom-right" />
    </>
  );
}

function NotFound() {
  return (
    <div className="flex min-h-svh flex-col items-center justify-center gap-3 bg-[#FAF8F5] p-6 text-center" data-testid="not-found-page">
      <img src="/lumio/lumio-confused.png" alt="Lumio confused" className="h-28 w-28 object-contain" />
      <h1 className="text-xl font-bold tracking-tight text-[#121214]">This page doesn't exist</h1>
      <a href="/" className="text-sm font-medium text-[#6B4CFF] hover:underline" data-testid="not-found-home-link">
        Back to LumioFlow
      </a>
    </div>
  );
}
