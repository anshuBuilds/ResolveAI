import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Activity, FileDown, ArrowRight, Paperclip, X } from "lucide-react";
import { api, base, cache, useData, type Project } from "./api";
export type Incident = {
  id: number;
  project_id: number;
  title: string;
  service: string;
  description: string;
  severity: string;
  environment: string;
  status: string;
  occurred_at: string;
  run_id?: number;
  diagnosis?: string;
  resolution?: string;
  confirmed?: { diagnosis: string; resolution: string };
};
type Claim = { description: string; evidence_ids: string[] };
type Report = {
  summary: string;
  confidence: string;
  observations: Claim[];
  alternative_hypotheses: Claim[];
  probable_root_cause: Claim | null;
  recommendations: string[];
  verification_steps: string[];
  missing_information: string[];
  limitations: string[];
  affected_services: string[];
};
export type Evidence = {
  code: string;
  source: {
    text: string;
    name?: string;
    link?: string;
    timestamp?: string;
    page?: number;
    heading?: string;
  };
};
export type Run = {
  id: number;
  incident: Incident;
  status: string;
  mode: string;
  events: { id: number; created_at: string; kind: string; detail: string }[];
  tools: {
    id: number;
    name: string;
    duration_ms: number;
    success: boolean;
    result: unknown;
  }[];
  evidence: Evidence[];
  report?: Report;
};
export const levels = ["Critical", "High", "Medium", "Low"];
export function NewRun({ projects }: { projects: Project[] }) {
  const navigate = useNavigate();
  const [busy, set] = useState(false);
  const [project, pick] = useState(projects.find((p) => !p.archived));
  if (!project)
    return (
      <a className="btn" href="/projects">
        Create a project first
      </a>
    );
  return (
    <form
      className="card stack"
      onSubmit={async (e) => {
        e.preventDefault();
        set(true);
        const form = new FormData(e.currentTarget);
        const files = form.getAll("logs") as File[];
        form.delete("logs");
        try {
          const incident = await api<Incident>("/incidents", {
            ...Object.fromEntries(form),
            occurred_at: new Date(
              String(form.get("occurred_at")),
            ).toISOString(),
          });
          for (const file of files)
            if (file.size) {
              const f = new FormData();
              f.set("file", file);
              await api("/incidents/" + incident.id + "/logs", f);
            }
          const run = await api<Run>(
            "/incidents/" + incident.id + "/investigations",
            {},
          );
          cache.invalidateQueries();
          navigate("/runs/" + run.id);
        } catch (error) {
          toast.error(String(error));
        } finally {
          set(false);
        }
      }}
    >
      <div className="grid2">
        <label>
          Project
          <select
            name="project_id"
            value={project.id}
            onChange={(e) =>
              pick(projects.find((p) => p.id === +e.target.value))
            }
          >
            {projects
              .filter((p) => !p.archived)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
          </select>
        </label>
        <label>
          Environment
          <input
            key={project.id}
            required
            name="environment"
            defaultValue={project.environment}
          />
        </label>
      </div>
      <label>
        Incident title
        <input
          name="title"
          placeholder="Payment requests timing out"
          required
          maxLength={120}
        />
      </label>
      <label>
        Description
        <textarea
          required
          rows={4}
          maxLength={5000}
          name="description"
          placeholder="What changed? Include symptoms and the expected behavior."
        />
      </label>
      <div className="grid2">
        <label>
          Affected service
          <input
            key={project.id}
            name="service"
            required
            defaultValue={project.name}
          />
        </label>
        <label>
          Severity
          <select name="severity" defaultValue="High">
            {levels.map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </label>
        <label>
          Incident time
          <input
            type="datetime-local"
            name="occurred_at"
            required
            defaultValue={new Date(
              Date.now() - new Date().getTimezoneOffset() * 60000,
            )
              .toISOString()
              .slice(0, 16)}
          />
        </label>
        <label>
          Window (± minutes)
          <input
            name="window_minutes"
            type="number"
            min={1}
            max={43200}
            defaultValue={60}
          />
        </label>
      </div>
      <label>
        <span className="row">
          <Paperclip size={15} />
          Log files
        </span>
        <input
          name="logs"
          type="file"
          multiple
          accept=".txt,.json,.jsonl,.log"
        />
      </label>
      <p>GitHub · {project.repository || "No repository connected"}</p>
      <button disabled={busy}>
        {busy ? "Preparing…" : "Start investigation"}
        <ArrowRight size={16} />
      </button>
    </form>
  );
}
export function ReportView({
  report: r,
  open,
}: {
  report: Report;
  open: (code: string) => void;
}) {
  function claim(c: Claim) {
    return (
      <div key={c.description}>
        {c.description}{" "}
        {c.evidence_ids.map((id) => (
          <button className="cite" key={id} onClick={() => open(id)}>
            {id}
          </button>
        ))}
      </div>
    );
  }
  return (
    <article className="stack card">
      <div className="row between">
        <h2>Investigation report</h2>
        <span className="pill">{r.confidence} confidence</span>
      </div>
      <p>
        {r.summary} · {r.affected_services.join(", ")}
      </p>
      <section className="cause">
        <h3>Probable root cause</h3>
        {r.probable_root_cause
          ? claim(r.probable_root_cause)
          : "Insufficient evidence to identify a root cause."}
      </section>
      <h3>Observed symptoms</h3>
      {r.observations.map(claim)}
      {r.alternative_hypotheses.length > 0 && (
        <>
          <h3>Alternative hypotheses</h3>
          {r.alternative_hypotheses.map(claim)}
        </>
      )}
      {Object.entries({
        "Recommended actions": r.recommendations,
        Verification: r.verification_steps,
        "Missing information": r.missing_information,
        Limitations: r.limitations,
      }).map(([title, list]) => (
        <section key={title}>
          <h3>{title}</h3>
          {list.map((v) => (
            <p key={v}>{v}</p>
          ))}
        </section>
      ))}
    </article>
  );
}
export function Live() {
  const { id } = useParams();
  const path = "/investigations/" + id;
  const [code, open] = useState("");
  const [poll, interval] = useState<number | false>(2000);
  const { data: run, error } = useData<Run>(path, poll);
  const active = run && ["running", "queued"].includes(run.status);
  useEffect(() => {
    if (!active) {
      if (run) interval(false);
      return;
    }
    interval(5000);
    const s = new EventSource(base + path + "/events");
    const update = () => cache.invalidateQueries({ queryKey: [path] });
    s.onmessage = update;
    s.addEventListener("done", () => {
      s.close();
      update();
    });
    s.onerror = () => interval(2000);
    return () => s.close();
  }, [active, path, !!run]);
  if (error) return <p role="alert">{error.message}</p>;
  if (!run) return <div className="skeleton" />;
  const i = run.incident;
  const selected = run.evidence.find((e) => e.code === code);
  return (
    <div className="investigation">
      <aside className="card stack">
        <h2>{i.title}</h2>
        <div>
          {i.service} · {i.environment}
        </div>
        <span className="pill">{i.severity}</span>
        <p>{i.description}</p>
        <h3>Timeline</h3>
        {run.events.map((e) => (
          <div key={e.id} className="event">
            <small>{new Date(e.created_at).toLocaleTimeString()}</small>
            {e.kind}
            <p>
              {e.kind === "Tool executed" ? e.detail.split(" · ")[0] : e.detail}
            </p>
          </div>
        ))}
      </aside>
      <div className="stack">
        <div className="card stack">
          <div className="row">
            <Activity size={18} /> Investigation #{id} · {run.status} ·{" "}
            {run.mode}
          </div>
          {active && (
            <button
              onClick={() =>
                api(path + "/cancel", {})
                  .then(() => cache.invalidateQueries())
                  .catch((e) => toast.error(String(e)))
              }
            >
              Cancel investigation
            </button>
          )}
          {run.tools.map((t) => (
            <details key={t.id}>
              <summary>
                {t.name} · {t.success ? "Completed" : "Failed"} ·{" "}
                {t.duration_ms} ms
              </summary>
              <pre>{JSON.stringify(t.result, null, 2)}</pre>
            </details>
          ))}
        </div>
        {run.report && (
          <>
            <ReportView report={run.report} open={open} />
            <div className="row">
              {["pdf", "md"].map((f) => (
                <a
                  key={f}
                  className="btn"
                  href={base + path + "/report?format=" + f}
                >
                  <FileDown size={15} />
                  {f.toUpperCase()}
                </a>
              ))}
            </div>
          </>
        )}
      </div>
      <aside className="card stack">
        <h2>Evidence ({run.evidence.length})</h2>
        {run.evidence.map((e) => (
          <button className="source" key={e.code} onClick={() => open(e.code)}>
            <strong>{e.code}</strong>
            {e.source.heading || e.source.name || e.source.text.slice(0, 96)}
          </button>
        ))}
      </aside>
      {selected && (
        <dialog
          ref={(el) => {
            if (el && !el.open) el.showModal();
          }}
          onClose={() => open("")}
          className="card"
        >
          <div className="row between">
            <h2>
              {selected.code} · {selected.source.name}
            </h2>
            <button
              className="quiet"
              onClick={() => open("")}
              aria-label="Close"
            >
              <X />
            </button>
          </div>
          <pre>{JSON.stringify(selected.source, null, 2)}</pre>
          {selected.source.link && (
            <a href={selected.source.link} target="_blank" rel="noreferrer">
              View on GitHub
            </a>
          )}
        </dialog>
      )}
    </div>
  );
}
