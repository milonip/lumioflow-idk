// The dashboard app shell: sidebar + topbar + outlet. Every module page renders
// inside it and receives the shared context (user, active project, AI status).
import { useState } from "react";
import { NavLink, Outlet, useNavigate, useOutletContext } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Brain,
  Compass,
  FlaskConical,
  IndianRupee,
  LayoutDashboard,
  ListChecks,
  Menu,
  MessageCircle,
  Palette,
  Plus,
  Rocket,
  Settings as SettingsIcon,
  Target,
  Home,
  CreditCard,
  ShieldCheck,
} from "lucide-react";
import { apiPost } from "@/lib/api";
import { endSession } from "@/lib/session";
import { useMe } from "@/lib/auth";
import { pickActiveProject, saveActiveProject, useAiStatus, useBilling, useProjects } from "@/lib/project";
import TrialNotice from "@/components/TrialNotice";
import type { AiStatus, Project, Stage, User } from "@/types";
import { STAGE_LABELS } from "@/types";
import Lumio from "@/components/Lumio";
import { AiModeBadge } from "@/components/shared";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

export interface DashboardContext {
  me: User;
  activeProject: Project | undefined;
  projects: Project[];
  aiStatus: AiStatus | undefined;
  selectProject: (id: string) => void;
}

export function useDash(): DashboardContext {
  return useOutletContext<DashboardContext>();
}

const NAV = [
  {
    section: "Workspace",
    items: [
      { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true, testid: "nav-dashboard" },
      { to: "/dashboard/cofounder", label: "AI Co-Founder", icon: MessageCircle, testid: "nav-cofounder" },
      { to: "/dashboard/business-brain", label: "Business Brain", icon: Brain, testid: "nav-brain" },
    ],
  },
  {
    section: "Build",
    items: [
      { to: "/dashboard/discover", label: "Discover", icon: Compass, testid: "nav-discover" },
      { to: "/dashboard/validate", label: "Validate", icon: FlaskConical, testid: "nav-validate" },
      { to: "/dashboard/strategy", label: "Strategy", icon: Target, testid: "nav-strategy" },
      { to: "/dashboard/financials", label: "Financials", icon: IndianRupee, testid: "nav-financials" },
      { to: "/dashboard/brand", label: "Brand & Product", icon: Palette, testid: "nav-brand" },
      { to: "/dashboard/launch", label: "Launch", icon: Rocket, testid: "nav-launch" },
    ],
  },
  {
    section: "Account",
    items: [
      { to: "/billing", label: "Billing", icon: CreditCard, testid: "nav-billing" },
      { to: "/dashboard/settings", label: "Settings", icon: SettingsIcon, testid: "nav-settings" },
      { to: "/", label: "Home", icon: Home, end: true, testid: "nav-home" },
    ],
  },
];

const ADMIN_GROUP = {
  section: "Admin",
  items: [{ to: "/admin", label: "Admin console", icon: ShieldCheck, end: true, testid: "nav-admin" }],
};

function NavLinks({ onNavigate, isAdmin }: { onNavigate?: () => void; isAdmin?: boolean }) {
  return (
    <nav className="flex flex-1 flex-col gap-5 overflow-y-auto px-3 py-4" data-testid="sidebar-nav">
      {(isAdmin ? [...NAV, ADMIN_GROUP] : NAV).map((group) => (
        <div key={group.section}>
          <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-[#8A8494]">
            {group.section}
          </p>
          <ul className="flex flex-col gap-0.5">
            {group.items.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={onNavigate}
                  data-testid={item.testid}
                  className={({ isActive }) =>
                    `flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors duration-150 ${
                      isActive
                        ? "bg-[#121214] font-medium text-white shadow-sm"
                        : "font-medium text-[#5C5862] hover:bg-[#EAE5DC] hover:text-[#121214]"
                    }`
                  }
                >
                  <span className="flex items-center gap-3">
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </span>
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 px-5 py-5">
      <img src="/lumio/lumio-hero-point.png" alt="Lumio" className="h-9 w-9 rounded-lg object-contain" />
      {!compact && (
        <span className="flex flex-col leading-none">
          <span className="font-display text-[19px] leading-[0.85] text-[#0B0B0B]">LumioFlow<span className="text-[#6B3CFF]">*</span></span>
          <span className="mt-1 text-[10px] font-semibold tracking-[0.06em] text-[#0B0B0B]/50" data-testid="app-brand-byline">by Kuriq Technologies</span>
        </span>
      )}
    </div>
  );
}

function NewProjectDialog({
  open,
  onOpenChange,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  onCreated: (p: Project) => void;
}) {
  const [name, setName] = useState("");
  const [stage, setStage] = useState<Stage>("exploring_idea");
  const queryClient = useQueryClient();
  const create = useMutation({
    mutationFn: () => apiPost<Project>("/projects", { name, stage, description: "" }),
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      toast.success(`Project "${project.name}" created`);
      onCreated(project);
      onOpenChange(false);
      setName("");
    },
    onError: (error: Error) => toast.error(error.message),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Start another project</DialogTitle>
          <DialogDescription>
            Each project keeps its own research, validation, strategy and documents. You can shape it with a full
            onboarding afterwards.
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-4 py-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="project-name">Project name</Label>
            <Input
              id="project-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Chai subscribers club"
              data-testid="new-project-name-input"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label>Stage</Label>
            <Select value={stage} onValueChange={(v) => setStage(v as Stage)}>
              <SelectTrigger data-testid="new-project-stage-select">
                <SelectValue>{STAGE_LABELS[stage]}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {(Object.keys(STAGE_LABELS) as Stage[]).map((s) => (
                  <SelectItem key={s} value={s}>
                    {STAGE_LABELS[s]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" size="sm" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            size="sm"
            disabled={!name.trim() || create.isPending}
            onClick={() => create.mutate()}
            data-testid="new-project-create-button"
          >
            {create.isPending ? "Creating…" : "Create project"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function DashboardLayout() {
  const { data: me } = useMe();
  const { data: projects, isLoading } = useProjects();
  const { data: aiStatus } = useAiStatus();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [newProjectOpen, setNewProjectOpen] = useState(false);
  const { data: billing } = useBilling();
  const queryClient = useQueryClient();
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeProject = pickActiveProject(projects, activeId ?? me?.active_project_id);

  const selectProject = (id: string) => {
    setActiveId(id);
    saveActiveProject(id)
      .then((u) => queryClient.setQueryData(["me"], u))
      .catch(() => toast.error("Couldn't remember this project choice"));
  };

  const sidebarBody = (onNavigate?: () => void) => (
    <div className="flex h-full flex-col bg-[#F4F0EB]">
      <Brand compact={false} />
      <NavLinks onNavigate={onNavigate} isAdmin={me?.is_admin} />
      <div className="border-t border-[#E2DDD3] p-4">
        {aiStatus ? <AiModeBadge mode={aiStatus.mode} provider={aiStatus.provider} /> : null}
      </div>
    </div>
  );

  if (isLoading || !me) {
    return (
      <div className="flex min-h-svh items-center justify-center bg-[#FAF8F5]">
        <Lumio mood="thinking" size="md" />
      </div>
    );
  }

  return (
    <div className="min-h-svh bg-[#FAF8F5]" data-testid="dashboard-shell">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-[#E2DDD3] lg:block">
        {sidebarBody()}
      </aside>

      <div className="min-w-0 lg:pl-64">
        {/* Topbar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-[#E8E4DD] bg-[#FAF8F5]/90 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-2">
            <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
              <SheetTrigger
                render={<Button variant="ghost" size="icon" className="lg:hidden" data-testid="mobile-menu-button" />}
              >
                <Menu className="h-5 w-5" />
              </SheetTrigger>
              <SheetContent side="left" className="w-72 border-[#E2DDD3] bg-[#F4F0EB] p-0">
                <SheetTitle className="sr-only">Navigation</SheetTitle>
                {sidebarBody(() => setMobileOpen(false))}
              </SheetContent>
            </Sheet>

            {/* Project switcher */}
            <DropdownMenu>
              <DropdownMenuTrigger
                render={<Button variant="outline" size="sm" className="max-w-56 gap-2" data-testid="project-switcher" />}
              >
                <ListChecks className="h-4 w-4 text-[#6B4CFF]" />
                <span className="truncate">{activeProject ? activeProject.name : "No project yet"}</span>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start" className="w-64">
                <DropdownMenuGroup>
                <DropdownMenuLabel>Your projects</DropdownMenuLabel>
                {(projects ?? []).map((p) => (
                  <DropdownMenuItem
                    key={p.id}
                    onClick={() => selectProject(p.id)}
                    data-testid={`project-option-${p.id}`}
                  >
                    <span className="truncate">{p.name}</span>
                    {activeProject?.id === p.id ? <span className="ml-auto h-2 w-2 rounded-full bg-[#E5FF00]" /> : null}
                  </DropdownMenuItem>
                ))}
                </DropdownMenuGroup>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={() => setNewProjectOpen(true)} data-testid="new-project-menu-item">
                  <Plus className="h-4 w-4" /> New project
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>

          <div className="flex items-center gap-2">
            {billing ? <TrialNotice billing={billing} variant="chip" /> : null}
            {activeProject ? (
              <span
                data-testid="active-project-stage"
                className="hidden rounded-full border border-[#E8E4DD] bg-white px-2.5 py-0.5 text-xs font-medium text-[#5C5862] sm:inline-flex"
              >
                {STAGE_LABELS[activeProject.stage]}
              </span>
            ) : null}
            <DropdownMenu>
              <DropdownMenuTrigger
                className="flex h-9 w-9 items-center justify-center rounded-full bg-[#121214] text-sm font-semibold text-[#E5FF00] transition-transform duration-150 active:scale-95"
                data-testid="user-menu-button"
                aria-label="Account menu"
              >
                {(me?.name ?? "?").slice(0, 1).toUpperCase()}
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-52">
                <DropdownMenuGroup>
                  <DropdownMenuLabel>
                    <span className="block truncate text-sm text-[#121214]">{me?.name}</span>
                    <span className="block truncate text-xs font-normal text-[#8A8494]">{me?.email}</span>
                  </DropdownMenuLabel>
                </DropdownMenuGroup>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={() => navigate("/dashboard/settings")} data-testid="user-menu-settings">
                  <SettingsIcon className="h-4 w-4" /> Settings
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={() => void endSession()}
                  variant="destructive"
                  data-testid="user-menu-logout"
                >
                  Log out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl p-4 sm:p-6 lg:p-8">
          {billing ? <TrialNotice billing={billing} variant="banner" /> : null}
          <Outlet context={{ me, activeProject, projects: projects ?? [], aiStatus, selectProject }} />
        </main>
      </div>

      <NewProjectDialog
        open={newProjectOpen}
        onOpenChange={setNewProjectOpen}
        onCreated={(p) => {
          selectProject(p.id);
          navigate("/dashboard");
        }}
      />
    </div>
  );
}
