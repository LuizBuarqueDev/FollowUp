export type ConnectionMethod = "GET" | "POST";

const statuses = ["idle", "awaiting_scan", "connected", "disconnected", "error"] as const;
type ConnectionStatus = (typeof statuses)[number];

export type Connection = {
  status: ConnectionStatus;
  qr: { image: string; expiresAt: number } | null;
};

export type ConnectionResult =
  | { kind: "connection"; connection: Connection }
  | { kind: "expired" | "disabled" | "rateLimited" | "unavailable" };

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object";
}

function readQr(value: unknown): Connection["qr"] {
  if (value === null) return null;

  if (
    !isRecord(value) ||
    typeof value.image_data_url !== "string" ||
    !/^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/.test(value.image_data_url) ||
    typeof value.expires_at !== "string"
  ) {
    throw new Error("Invalid QR code");
  }

  const expiresAt = Date.parse(value.expires_at);
  if (!Number.isFinite(expiresAt)) throw new Error("Invalid QR expiration");
  return { image: value.image_data_url, expiresAt };
}

export async function requestConnection(
  method: ConnectionMethod,
  token: string,
  signal: AbortSignal,
): Promise<ConnectionResult> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!baseUrl) return { kind: "unavailable" };

  const url = new URL("/v1/connection", baseUrl);
  const response = await fetch(url, {
    method,
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    headers: { Authorization: `Bearer ${token}` },
    signal,
  });

  switch (response.status) {
    case 401: return { kind: "expired" };
    case 403: return { kind: "disabled" };
    case 429: return { kind: "rateLimited" };
  }
  if (!response.ok) return { kind: "unavailable" };

  const payload: unknown = await response.json();
  if (!isRecord(payload)) return { kind: "unavailable" };

  const status = statuses.find((candidate) => candidate === payload.status);
  if (!status) return { kind: "unavailable" };

  const qr = status === "awaiting_scan" ? readQr(payload.qr_code) : null;
  return { kind: "connection", connection: { status, qr } };
}
