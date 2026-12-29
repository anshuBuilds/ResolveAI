import { useState } from "react";
import { api, cache, useData, type Project } from "./api";
import { type Incident, levels } from "./Investigation";
import { Severity } from "./Dashboard";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

export function Pager({
  offset,
  change,
  count,
  size = 20,
}: {
  offset: number;
  change: (n: number) => void;
  count: number;
  size?: number;
}) {
  return (
    <div className="row">
      <button
        className="secondary"
        disabled={!offset}
        onClick={() => change(offset - size)}
      >
        Previous
      </button>
      Page {offset / size + 1}
      <button
        className="secondary"
        disabled={count < size}
        onClick={() => change(offset + size)}
      >
        Next
      </button>
    </div>
  );
}
export function History({ projects }: { projects: Project[] }) {
  const [params, set] = useSearchParams();
  const navigate = useNavigate();
  const offset = Number(params.get("offset") || 0);
  const { data: runs, error } = useData<
    (Incident & { run_status: string; investigated_at: string })[]
  >("/investigations?" + params);
  function update(k: string, value: string) {
    const p = new URLSearchParams(params);
    p.set("offset", "0");
    p.set(k, value);
    set(p, { replace: true });
  }
  return (
    <div className="stack">
      <div className="row wrap">
        <input
          placeholder="Search incident or service"
          aria-label="Search"
          value={params.get("q") || ""}
          onChange={(e) => update("q", e.target.value)}
        />
        <select
          aria-label="Project"
          value={params.get("project_id") || 0}
          onChange={(e) => update("project_id", e.target.value)}
        >
          <option value={0}>All projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        {Object.entries({
          severity: levels,
          status: ["Open", "Investigating", "Investigated", "Resolved"],
        }).map(([key, values]) => (
          <select
            key={key}
            aria-label={key}
            value={params.get(key) || ""}
            onChange={(e) => update(key, e.target.value)}
          >
            <option value="">Any {key}</option>
            {values.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        ))}
      </div>
      {error?.message}
      {runs?.length === 0 && <p>No matching incidents.</p>}
      {runs?.map((r) => (
        <article className="card stack" key={r.run_id || "i" + r.id}>
          <div className="row between wrap">
            <h2>{r.title}</h2>
            <Severity value={r.severity} />
          </div>
          <p>
            {r.service} · {r.environment} ·{" "}
            {new Date(r.investigated_at || r.occurred_at).toLocaleString()} ·{" "}
            {r.status} {r.run_status && " / " + r.run_status}
          </p>
          <div className="row wrap">
            {r.run_id && (
              <Link className="btn" to={"/runs/" + r.run_id}>
                View run #{r.run_id}
              </Link>
            )}
            <Link className="btn secondary" to={"/logs?incident=" + r.id}>
              Inspect logs
            </Link>
            {["Open", "Investigated"].includes(r.status) && (
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    const run = await api<{ id: number }>(
                      "/incidents/" + r.id + "/investigations",
                      {},
                    );
                    navigate("/runs/" + run.id);
                  } catch (e) {
                    toast.error(String(e));
                  }
                }}
              >
                Investigate
              </button>
            )}
          </div>
          {r.diagnosis ? (
            <p>
              Confirmed · {r.diagnosis} — {r.resolution}
            </p>
          ) : (
            ["Open", "Investigated"].includes(r.status) && (
              <details>
                <summary>Confirm or correct diagnosis</summary>
                <form
                  className="stack"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    try {
                      await api(
                        "/incidents/" + r.id + "/resolve",
                        Object.fromEntries(new FormData(e.currentTarget)),
                      );
                      cache.invalidateQueries();
                      toast.success("Resolution saved");
                    } catch (e) {
                      toast.error(String(e));
                    }
                  }}
                >
                  <label>
                    Confirmed diagnosis
                    <input required name="diagnosis" />
                  </label>
                  <label>
                    Resolution
                    <textarea required name="resolution" />
                  </label>
                  <button>Resolve incident</button>
                </form>
              </details>
            )
          )}
        </article>
      ))}
      <Pager
        offset={offset}
        count={runs?.length || 0}
        change={(n) => update("offset", String(n))}
      />
    </div>
  );
}

type Logs = {
  entries: {
    id: number;
    message: string;
    timestamp: string;
    level: string;
    exception: string;
    stack: string;
    trace_id: string;
  }[];
  groups: { fingerprint: string; count: number }[];
  exceptions: { exception: string; count: number }[];
};
export function Explorer() {
  const [params, set] = useSearchParams();
  const { data: incidents = [] } = useData<Incident[]>("/incidents?limit=100");
  const id = params.get("incident") || incidents[0]?.id;
  const [filters, filter] = useState("");
  const [offset, page] = useState(0);
  const path = "/incidents/" + id + "/logs";
  const { data, error } = useData<Logs>(
    id ? path + "?limit=20&offset=" + offset + "&" + filters : "",
  );
  if (!id)
    return <p>Create an incident or load a sample to inspect its logs.</p>;
  return (
    <div className="stack">
      <div className="row wrap">
        <select
          aria-label="Incident"
          value={id}
          onChange={(e) => {
            set({ incident: e.target.value });
            page(0);
          }}
        >
          {incidents.map((r) => (
            <option key={r.id} value={r.id}>
              #{r.id} {r.title}
            </option>
          ))}
        </select>
        <label className="btn secondary">
          Upload logs
          <input
            className="sr-only"
            type="file"
            accept=".json,.jsonl,.log,.txt"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              const fd = new FormData();
              fd.append("file", f);
              try {
                await api(path, fd);
                cache.invalidateQueries();
                toast.success("Logs imported");
              } catch (e) {
                toast.error(String(e));
              }
            }}
          />
        </label>
      </div>
      <form
        className="card row wrap"
        onSubmit={(e) => {
          e.preventDefault();
          const p = new URLSearchParams();
          new FormData(e.currentTarget).forEach((v, k) => {
            if (v)
              p.set(
                k,
                ["start", "end"].includes(k)
                  ? new Date(String(v)).toISOString()
                  : String(v),
              );
          });
          filter(String(p));
          page(0);
        }}
      >
        <input
          name="q"
          aria-label="Search logs"
          placeholder="Search logs or trace ID"
        />
        <select name="level" aria-label="Level">
          <option value="">All levels</option>
          {["DEBUG", "INFO", "WARN", "ERROR", "CRITICAL", "FATAL", "TRACE"].map(
            (v) => (
              <option key={v}>{v}</option>
            ),
          )}
        </select>
        <input
          name="exception"
          placeholder="Exception type"
          aria-label="Exception"
          list="types"
        />
        <datalist id="types">
          {data?.exceptions.map((x) => (
            <option key={x.exception} value={x.exception} />
          ))}
        </datalist>
        <label>
          From
          <input type="datetime-local" name="start" />
        </label>
        <label>
          Until
          <input type="datetime-local" name="end" />
        </label>
        <button>Filter</button>
      </form>
      {error?.message}
      <section className="card stack">
        <h2>Frequent errors</h2>
        {data?.groups.length === 0 && <p>No errors for these filters.</p>}
        {data?.groups.slice(0, 5).map((g, n) => (
          <code key={n}>
            {g.count} × {g.fingerprint}
          </code>
        ))}
      </section>
      <div className="card scroll">
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Level</th>
              <th>Message and stack</th>
            </tr>
          </thead>
          <tbody>
            {data?.entries.map((e) => (
              <tr key={e.id}>
                <td>
                  {e.timestamp
                    ? new Date(e.timestamp).toLocaleString()
                    : "Undated"}
                </td>
                <td>{e.level}</td>
                <td>
                  <details>
                    <summary>{e.message.slice(0, 120)}</summary>
                    <pre>{JSON.stringify(e, null, 2)}</pre>
                  </details>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager offset={offset} count={data?.entries.length || 0} change={page} />
    </div>
  );
}
