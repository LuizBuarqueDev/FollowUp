import "server-only";

export class AdminApiError extends Error {
  constructor(readonly status: number) {
    super("Falha na API administrativa");
  }
}

export async function adminRequest<T>(
  path: string,
  options: { method?: "GET" | "POST" | "PATCH" | "DELETE"; token?: string; body?: object } = {},
): Promise<T> {
  const baseUrl = process.env.FOLLOWUP_API_BASE_URL || process.env.NEXT_PUBLIC_API_BASE_URL;
  const key = process.env.FOLLOWUP_ADMIN_API_KEY;
  if (!baseUrl || !key) throw new AdminApiError(503);

  const headers = new Headers({ "X-FollowUp-Admin-Key": key });
  if (options.token) headers.set("Authorization", `Bearer ${options.token}`);
  if (options.body) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(new URL(`/v1/admin/${path}`, baseUrl), {
      method: options.method ?? "GET",
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    throw new AdminApiError(503);
  }

  if (!response.ok) throw new AdminApiError(response.status);
  return (response.status === 204 ? undefined : await response.json()) as T;
}
