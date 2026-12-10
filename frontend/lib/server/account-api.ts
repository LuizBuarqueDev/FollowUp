import "server-only";

export class AccountApiError extends Error {
  constructor(readonly status: number) {
    super("Falha na API de contas");
  }
}

export async function accountRequest<T>(
  account: "admin" | "seller",
  path: string,
  options: { method?: "GET" | "POST" | "PATCH" | "DELETE"; token?: string; body?: object } = {},
): Promise<T> {
  const baseUrl = process.env.FOLLOWUP_API_BASE_URL || process.env.NEXT_PUBLIC_API_BASE_URL;
  const key = process.env.FOLLOWUP_ADMIN_API_KEY;
  if (!baseUrl || !key) throw new AccountApiError(503);

  const headers = new Headers({ "X-FollowUp-Admin-Key": key });
  if (options.token) headers.set("Authorization", `Bearer ${options.token}`);
  if (options.body) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(new URL(`/v1/${account}/${path}`, baseUrl), {
      method: options.method ?? "GET",
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    throw new AccountApiError(503);
  }

  if (!response.ok) throw new AccountApiError(response.status);
  return (response.status === 204 ? undefined : await response.json()) as T;
}
