import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import { Toaster, toast } from "sonner";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Activity } from "lucide-react";
import { api, cache, useData, type Account } from "./api";
import { Workspace } from "./Workspace";
import "@fontsource-variable/inter";
import "./style.css";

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
const schema = z.object({
  email: z.email(),
  password: z.string().min(10).max(128),
});
function App() {
  const { data: user, isPending } = useData<Account>("/auth/me");
  const [signup, toggle] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema) });
  if (isPending) return <div className="skeleton" />;
  if (user) return <Workspace user={user} />;
  return (
    <main className="login">
      <form
        className="card stack"
        onSubmit={handleSubmit(async (data) => {
          try {
            const me = await api(
              "/auth/" + (signup ? "register" : "login"),
              data,
            );
            cache.clear();
            cache.setQueryData(["/auth/me"], me);
          } catch (e) {
            toast.error(String(e));
          }
        })}
      >
        <Brand />
        <h1>{signup ? "Create your account" : "Sign in to your workspace"}</h1>
        <label>
          Email
          <input type="email" {...register("email")} autoComplete="email" />
          {errors.email?.message}
        </label>
        <label>
          Password
          <input
            type="password"
            {...register("password")}
            autoComplete={signup ? "new-password" : "current-password"}
          />
          {errors.password?.message}
        </label>
        <button disabled={isSubmitting}>
          {signup ? "Create account" : "Sign in"}
        </button>
        <button className="quiet" type="button" onClick={() => toggle(!signup)}>
          {signup ? "Back to sign in" : "Create a new account"}
        </button>
      </form>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={cache}>
    <BrowserRouter>
      <App />
      <Toaster richColors />
    </BrowserRouter>
  </QueryClientProvider>,
);
