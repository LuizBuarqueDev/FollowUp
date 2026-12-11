import {
  connectionStatuses,
  type Connection,
  type ConnectionAction,
  type ConnectionResult,
} from "../connection-types";

const methods: Record<ConnectionAction, "GET" | "POST"> = {
  refresh: "GET",
  connect: "POST",
};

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
  action: ConnectionAction,
  signal: AbortSignal,
  linkToken?: string,
): Promise<ConnectionResult> {
  let url: string | URL = "/seller/connection";
  const headers = new Headers();
  if (linkToken) {
    const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
    if (!baseUrl) return { kind: "unavailable" };
    url = new URL("/v1/connection", baseUrl);
    headers.set("Authorization", `Bearer ${linkToken}`);
  } else if (action === "connect") {
    headers.set("X-FollowUp-Request", "connection");
  }

  const response = await fetch(url, {
    method: methods[action],
    cache: "no-store",
    credentials: linkToken ? "omit" : "same-origin",
    redirect: "error",
    headers,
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

  const status = connectionStatuses.find((candidate) => candidate === payload.status);
  if (!status) return { kind: "unavailable" };

  const qr = status === "awaiting_scan" ? readQr(payload.qr_code) : null;
  return { kind: "connection", connection: { status, qr } };
}
