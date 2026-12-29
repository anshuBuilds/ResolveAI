import { Knowledge } from "./Knowledge";
import { NewRun, Live } from "./Investigation";
import { Routes, Route } from "react-router-dom";
import { api, cache, useData, type Account, type Project } from "./api";
import { toast } from "sonner";
export function Workspace({ user }: { user: Account }) {
  const { data = [] } = useData<Project[]>("/projects");
  return (
    <main className="stack">
      <Routes>
        <Route path="/knowledge" element={<Knowledge projects={data} />} />
        <Route path="/runs/:id" element={<Live />} />
        <Route path="/" element={<NewRun projects={data} />} />
      </Routes>
      <h1>Projects · {user.mode}</h1>
      {data.map((p) => (
        <div key={p.id}>{p.name}</div>
      ))}
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await api(
              "/projects",
              Object.fromEntries(new FormData(e.currentTarget)),
            );
            cache.invalidateQueries();
          } catch (e) {
            toast.error(String(e));
          }
        }}
      >
        {["name", "language", "environment"].map((k) => (
          <label key={k}>
            {k}
            <input name={k} required />
          </label>
        ))}
        <button>Create project</button>
      </form>
    </main>
  );
}
