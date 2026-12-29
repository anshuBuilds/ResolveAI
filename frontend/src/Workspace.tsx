import { useState } from "react";
import {
  NavLink,
  Link,
  Routes,
  Route,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  Activity,
  LayoutDashboard,
  FolderKanban,
  Plus,
  History as Clock,
  Library,
  Logs,
  ChartNoAxesCombined,
  Sun,
  Moon,
  LogOut,
  Menu,
  FlaskConical,
  ChevronRight,
  Layers,
  Play,
} from "lucide-react";
import { api, cache, useData, type Account, type Project } from "./api";
import { toast } from "sonner";
import { Dashboard } from "./Dashboard";
import { NewRun, Live, type Incident } from "./Investigation";
import { History, Explorer } from "./History";
import { Knowledge } from "./Knowledge";
import { Evaluations } from "./Evaluations";
import { Button } from "./components/ui/button";

const sections = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/history", label: "Investigation history", icon: Clock },
  { to: "/logs", label: "Log explorer", icon: Logs },
  { to: "/knowledge", label: "Knowledge base", icon: Library },
  { to: "/evaluations", label: "Evaluations", icon: ChartNoAxesCombined },
];
export function Brand() {
  return (
    <div className="brand">
      <b>
        <Activity />
      </b>
      ResolveAI
    </div>
  );
}
function Projects({ projects }: { projects: Project[] }) {
  const [editing, edit] = useState<Project>();
  return (
    <div className="projects">
      <form
        className="card stack"
        key={editing?.id || 0}
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = Object.fromEntries(new FormData(form));
          try {
            await api(
              "/projects" + (editing ? "/" + editing.id : ""),
              { ...data, repository: data.repository || null },
              editing ? "PATCH" : "POST",
            );
            form.reset();
            edit(undefined);
            cache.invalidateQueries();
            toast.success("Project saved");
          } catch (e) {
            toast.error(String(e));
          }
        }}
      >
        <h2>{editing ? "Configure project" : "Create project"}</h2>
        <label>
          Application name
          <input
            required
            name="name"
            defaultValue={editing?.name}
            placeholder="Order Service"
          />
        </label>
        <label>
          Language
          <input
            required
            name="language"
            defaultValue={editing?.language}
            placeholder="Java"
          />
        </label>
        <label>
          Environment
          <input
            required
            name="environment"
            defaultValue={editing?.environment || "production"}
          />
        </label>
        <label>
          GitHub repository (optional)
          <input
            name="repository"
            defaultValue={editing?.repository || ""}
            placeholder="owner/repository"
          />
        </label>
        <Button>{editing ? "Save changes" : "Create project"}</Button>
        {editing && (
          <Button variant="ghost" type="button" onClick={() => edit(undefined)}>
            Cancel
          </Button>
        )}
      </form>
      <div className="stack">
        {!projects.length && (
          <p>
            Create an application to start collecting logs and documentation.
          </p>
        )}
        {projects.map((p) => (
          <article className="card stack" key={p.id}>
            <h2 className="row">
              <Layers size={18} />
              {p.name}
              {p.archived ? " · Archived" : ""}
            </h2>
            <p>
              {p.language} · {p.environment} · {p.repository || "No repository"}
            </p>
            <div className="row wrap">
              <button className="secondary" onClick={() => edit(p)}>
                Configure
              </button>
              <Link
                className="btn secondary"
                to={"/history?project_id=" + p.id}
              >
                History
              </Link>
              <button
                className="quiet"
                onClick={() =>
                  api("/projects/" + p.id, { archived: !p.archived }, "PATCH")
                    .then(() => cache.invalidateQueries())
                    .catch((e) => toast.error(String(e)))
                }
              >
                {p.archived ? "Restore" : "Archive"}
              </button>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
function Samples() {
  const { data, error } = useData<{ id: string; title: string }[]>("/samples");
  const [pending, set] = useState(false);
  const navigate = useNavigate();
  return (
    <section className="card stack">
      <h2 className="row">
        <FlaskConical size={18} />
        Sample incidents
      </h2>
      <p>
        Load synthetic logs, runbooks and fixture commits. Each sample starts a
        saved demo run.
      </p>
      {error?.message}
      {data?.map((r) => (
        <button
          className="source row between"
          disabled={pending}
          key={r.id}
          onClick={async () => {
            set(true);
            try {
              const i = await api<Incident>("/samples/" + r.id, {});
              const run = await api<{ id: number }>(
                "/incidents/" + i.id + "/investigations",
                {},
              );
              cache.invalidateQueries();
              navigate("/runs/" + run.id);
            } catch (e) {
              toast.error(String(e));
            } finally {
              set(false);
            }
          }}
        >
          {r.title}
          <Play size={15} />
        </button>
      ))}
    </section>
  );
}
export function Workspace({ user }: { user: Account }) {
  const {
    data: projects = [],
    isPending,
    error,
  } = useData<Project[]>("/projects");
  const { pathname } = useLocation();
  const [menu, show] = useState(false);
  const [dark, theme] = useState(localStorage.theme === "dark");
  const title =
    sections.find((s) => s.to === pathname)?.label ||
    (pathname === "/new" ? "New investigation" : "Investigation workspace");
  const demo = user.mode === "demo";
  return (
    <div
      className={"shell " + (dark ? "dark " : "") + (menu ? "expanded" : "")}
    >
      <nav>
        <Brand />
        <small>WORKSPACE</small>
        {sections.map(({ to, label, icon: Icon }, idx) => (
          <div key={to}>
            {idx === 3 && <small>ANALYSIS</small>}
            <NavLink to={to} end onClick={() => show(false)}>
              <Icon size={18} />
              {label}
            </NavLink>
          </div>
        ))}
        <div className="grow" />
        <div className="mode">
          <span className="row">
            <FlaskConical size={16} />
            {demo ? "Demo mode" : "Live mode"}
          </span>
          <p>{demo ? "Offline fixtures enabled" : "Configured providers"}</p>
        </div>
        <div className="account row">
          <b>{user.email[0].toUpperCase()}</b>
          <span title={user.email}>{user.email}</span>
          <button
            className="quiet"
            aria-label="Sign out"
            onClick={async () => {
              try {
                await api("/auth/logout", {});
                cache.clear();
                location.assign("/");
              } catch (e) {
                toast.error(String(e));
              }
            }}
          >
            <LogOut size={17} />
          </button>
        </div>
      </nav>
      <div className="body">
        <header className="row">
          <button
            className="quiet menu"
            aria-label="Toggle navigation"
            onClick={() => show(!menu)}
          >
            <Menu size={20} />
          </button>
          <span className="breadcrumb row">
            Workspace <ChevronRight size={14} />
          </span>
          {title}
          <div className="grow" />
          <span className="pill">{demo ? "Demo · Fixtures" : "Live"}</span>
          <button
            className="quiet"
            aria-label="Switch theme"
            onClick={() => {
              theme(!dark);
              localStorage.theme = dark ? "light" : "dark";
            }}
          >
            {dark ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </header>
        <main className="stack content">
          <div className="row between wrap">
            <h1>{title}</h1>
            {pathname != "/new" && (
              <Button asChild>
                <Link to="/new">
                  <Plus size={16} />
                  New investigation
                </Link>
              </Button>
            )}
          </div>
          {error ? (
            <p role="alert">{error.message}</p>
          ) : isPending ? (
            <div className="skeleton" />
          ) : (
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route
                path="/projects"
                element={<Projects projects={projects} />}
              />
              <Route
                path="/new"
                element={
                  <div className="charts">
                    <div>
                      <NewRun projects={projects} />
                    </div>
                    {demo && <Samples />}
                  </div>
                }
              />
              <Route
                path="/history"
                element={<History projects={projects} />}
              />
              <Route path="/logs" element={<Explorer />} />
              <Route
                path="/knowledge"
                element={<Knowledge projects={projects} />}
              />
              <Route path="/runs/:id" element={<Live />} />
              <Route path="/evaluations" element={<Evaluations />} />
              <Route
                path="*"
                element={<Link to="/">Return to dashboard</Link>}
              />
            </Routes>
          )}
        </main>
      </div>
    </div>
  );
}
