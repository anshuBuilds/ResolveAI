import { useState } from "react";
import { toast } from "sonner";
import { api, cache, useData, type Project } from "./api";
type Doc = {
  id: number;
  name: string;
  version: number;
  status: string;
  chunks: number;
  model: string;
};
type Hit = { id: number; name: string; text: string; heading: string };
export function Knowledge({ projects }: { projects: Project[] }) {
  const [selected, pick] = useState(0);
  const id = selected || projects[0]?.id;
  if (!id)
    return (
      <a className="btn" href="/projects">
        Create a project first
      </a>
    );
  return (
    <div className="stack">
      <label>
        Project
        <select value={id} onChange={(e) => pick(+e.target.value)}>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </label>
      <Documents key={id} id={id} />
    </div>
  );
}
function Documents({ id }: { id: number }) {
  const root = "/projects/" + id;
  const path = root + "/documents";
  const { data: docs, error } = useData<Doc[]>(path);
  const [preview, view] = useState(0);
  const { data: body } = useData<{ body: string }[]>(
    preview ? "/documents/" + preview : "",
  );
  const [pending, busy] = useState(false);
  const [hits, set] = useState<[string, Hit[]][]>([]);
  async function change(file?: File, doc?: number) {
    if (!file && !confirm("Delete this document and all indexed chunks?"))
      return;
    const form = new FormData();
    if (file) form.set("file", file);
    busy(true);
    try {
      await api(
        doc ? "/documents/" + doc : path,
        file ? form : undefined,
        file ? (doc ? "PUT" : "POST") : "DELETE",
      );
      view(0);
      set([]);
      toast.success("Knowledge base updated");
    } catch (e) {
      toast.error(String(e));
    } finally {
      busy(false);
      cache.invalidateQueries();
    }
  }
  return (
    <>
      <div className="card stack">
        <h2>Runbooks and documentation</h2>
        <label>
          Upload PDF, Markdown or text
          <input
            type="file"
            accept=".pdf,.md,.txt"
            disabled={pending}
            onChange={(e) => {
              if (e.target.files?.[0]) change(e.target.files[0]);
              e.target.value = "";
            }}
          />
        </label>
        {pending && <p>Processing document…</p>}
        {error?.message}
        {docs?.length === 0 && <p>No documents indexed for this project.</p>}
        {docs?.map((d) => (
          <div className="row between wrap" key={d.id}>
            <div>
              <strong>{d.name}</strong>
              <p>
                v{d.version} · {d.status} · {d.chunks} chunks · {d.model}
              </p>
            </div>
            <button
              className="secondary"
              onClick={() => view(d.id === preview ? 0 : d.id)}
            >
              Preview
            </button>
            <label className="btn secondary">
              Replace
              <input
                className="sr-only"
                type="file"
                disabled={pending}
                onChange={(e) => {
                  if (e.target.files?.[0]) change(e.target.files[0], d.id);
                  e.target.value = "";
                }}
              />
            </label>
            <button
              className="quiet"
              disabled={pending}
              onClick={() => change(undefined, d.id)}
            >
              Delete
            </button>
          </div>
        ))}
        {preview > 0 && <pre>{body?.map((r) => r.body).join("\n")}</pre>}
      </div>
      <section className="card stack">
        <h2>Retrieval playground</h2>
        <form
          className="row"
          onSubmit={async (e) => {
            e.preventDefault();
            const query = new FormData(e.currentTarget).get("query");
            busy(true);
            try {
              set(
                await Promise.all(
                  ["keyword", "vector", "hybrid"].map(
                    async (strategy) =>
                      [
                        strategy,
                        await api<Hit[]>(root + "/knowledge/search", {
                          query,
                          strategy,
                        }),
                      ] as [string, Hit[]],
                  ),
                ),
              );
            } catch (e) {
              toast.error(String(e));
            } finally {
              busy(false);
            }
          }}
        >
          <input
            className="grow"
            name="query"
            aria-label="Retrieval query"
            placeholder="Exception, symptom or configuration key"
            required
          />
          <button disabled={pending}>Compare</button>
        </form>
        <div className="grid3">
          {hits.map(([name, items]) => (
            <div className="stack" key={name}>
              <h3>{name}</h3>
              {!items.length && <p>No matches</p>}
              {items.map((r) => (
                <details key={r.id}>
                  <summary>
                    {r.name} · {r.heading}
                  </summary>
                  <pre>{r.text}</pre>
                </details>
              ))}
            </div>
          ))}
        </div>
      </section>
    </>
  );
}
