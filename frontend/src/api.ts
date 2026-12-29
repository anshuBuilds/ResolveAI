import { QueryClient, useQuery } from "@tanstack/react-query";
export const base = "/api/v1";
export const cache = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
export async function api<T>(
  path: string,
  data?: unknown,
  method = data === undefined ? "GET" : "POST",
): Promise<T> {
  const csrf =
    document.cookie
      .split("; ")
      .find((v) => v.startsWith("csrf="))
      ?.slice(5) || "";
  const file = data instanceof FormData;
  const response = await fetch(base + path, {
    method,
    headers: {
      "x-csrf-token": csrf,
      ...(file ? {} : { "Content-Type": "application/json" }),
    },
    body: file ? data : JSON.stringify(data),
  });
  if (response.status === 204) return undefined as T;
  const result = await response
    .json()
    .catch(() => ({ detail: "Service unavailable" }));
  if (!response.ok) {
    if (response.status === 401 && path != "/auth/me")
      cache.setQueryData(["/auth/me"], null);
    throw new Error(result.detail || "Request failed");
  }
  return result;
}
export function useData<T>(path: string, refresh: number | false = false) {
  return useQuery({
    queryKey: [path],
    queryFn: () => api<T>(path),
    enabled: !!path,
    refetchInterval: refresh,
  });
}
export type Account = { email: string; mode: string };
export type Project = {
  id: number;
  name: string;
  language: string;
  environment: string;
  repository: string | null;
  archived: boolean;
};
