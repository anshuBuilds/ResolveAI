import { useData } from "./api";
import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
  Legend,
} from "recharts";
type Metrics = Record<string, number | null>;
type Batch = {
  id: number;
  strategy: string;
  mode: string;
  created_at: string;
  metrics: Metrics;
  config: {
    model: string;
    split: string;
    dataset: string;
    top_k: number;
    ids: string[];
    embedding: string;
    prompt: string;
  };
};
type Result = {
  id: string;
  expected: string;
  diagnosis: string;
  expected_documents: string[];
  retrieved: string[];
  scores: Metrics;
};
const labels = [
  "accuracy",
  "recall",
  "citation_validity",
  "abstention",
  "evidence_coverage",
  "useful_selection",
  "completion",
];
function value(m: Metrics, key: string) {
  const n = m[key];
  return n == null
    ? "—"
    : labels.includes(key)
      ? (n * 100).toFixed(1) + "%"
      : Number(n.toFixed(key === "cost" ? 6 : 2));
}
export function Evaluations() {
  const { data: runs, error } = useData<Batch[]>("/evaluations");
  const [id, pick] = useState(0);
  const [fail, filter] = useState(false);
  const run = runs?.find((r) => r.id === id) || runs?.[0];
  const { data: cases } = useData<Result[]>(
    run ? "/evaluations/" + run.id + "/cases" : "",
  );
  if (error) return <p>{error.message}</p>;
  if (!runs) return <div className="skeleton" />;
  if (!run)
    return (
      <div className="card">
        Run the evaluation CLI with your account email to compare stored
        results. See the evaluation guide.
      </div>
    );
  const related = runs.filter(
    (r) =>
      r.mode === run.mode &&
      JSON.stringify(r.config.ids) === JSON.stringify(run.config.ids) &&
      r.config.model === run.config.model &&
      r.config.embedding === run.config.embedding &&
      r.config.prompt === run.config.prompt &&
      r.config.dataset === run.config.dataset &&
      r.config.top_k === run.config.top_k,
  );
  return (
    <div className="stack">
      <label>
        Run history
        <select value={run.id} onChange={(e) => pick(+e.target.value)}>
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              #{r.id} · {r.mode === "demo" ? "Offline fixtures" : "Live model"}{" "}
              · {r.strategy} · {r.config.dataset} · {r.config.split} ·{" "}
              {new Date(r.created_at).toLocaleString()}
            </option>
          ))}
        </select>
      </label>
      <div className="card stack">
        <h2>Strategy comparison</h2>
        <p>
          {run.config.model} · {run.config.embedding} · {run.metrics.cases}{" "}
          cases ·{" "}
          {run.mode === "demo"
            ? "Offline rule checks only. No live model scores."
            : "Live model with fixture commits"}
        </p>
        <ResponsiveContainer width="100%" height={170}>
          <BarChart
            data={related.map((r) => ({
              name: "#" + r.id + " " + r.strategy,
              accuracy: r.metrics.accuracy,
              recall: r.metrics.recall,
            }))}
          >
            <XAxis dataKey="name" />
            <YAxis domain={[0, 1]} />
            <Tooltip />
            <Legend iconType="circle" iconSize={9} />
            <Bar name="Accuracy" dataKey="accuracy" fill="#6265e4" radius={4} />
            <Bar name="Recall" dataKey="recall" fill="#23b6a0" radius={4} />
          </BarChart>
        </ResponsiveContainer>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Run</th>
                {[
                  "Accuracy",
                  "Recall@" + run.config.top_k,
                  "Citations",
                  "Abstention",
                  "Evidence",
                  "Tool selection",
                  "Completion",
                  "Steps",
                  "P50 ms",
                  "P95 ms",
                  "Input tokens",
                  "Output tokens",
                  "Cost USD",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {related.map((r) => (
                <tr key={r.id}>
                  <td>
                    <button className="cite" onClick={() => pick(r.id)}>
                      #{r.id} {r.strategy}
                    </button>
                  </td>
                  {[
                    ...labels,
                    "steps",
                    "p50_ms",
                    "p95_ms",
                    "input_tokens",
                    "output_tokens",
                    "cost",
                  ].map((k) => (
                    <td key={k}>{value(r.metrics, k)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>— indicates unavailable or inapplicable measurements.</p>
      </div>
      <section className="card stack">
        <div className="row between">
          <h2>Case results · #{run.id}</h2>
          <label className="row">
            <input
              type="checkbox"
              checked={fail}
              onChange={(e) => filter(e.target.checked)}
            />
            Failed diagnoses only
          </label>
        </div>
        {cases
          ?.filter((c) => !fail || !c.scores.accuracy)
          .map((c) => (
            <details key={c.id}>
              <summary>
                {c.id} · {c.scores.accuracy ? "Matched" : "Mismatch"} · Expected{" "}
                {c.expected} · Generated {c.diagnosis}
              </summary>
              <p>
                Expected documents · {c.expected_documents.join(", ") || "None"}
              </p>
              <p>Retrieved · {c.retrieved.join(", ") || "None"}</p>
              <pre>{JSON.stringify(c, null, 2)}</pre>
            </details>
          ))}
      </section>
    </div>
  );
}
