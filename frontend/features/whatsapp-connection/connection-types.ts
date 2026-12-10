export const connectionStatuses = ["idle", "awaiting_scan", "connected", "disconnected", "error"] as const;

export type ConnectionStatus = (typeof connectionStatuses)[number];
export type ConnectionAction = "refresh" | "connect";

export type Connection = {
  status: ConnectionStatus;
  qr: { image: string; expiresAt: number } | null;
};

export type ConnectionResult =
  | { kind: "connection"; connection: Connection }
  | { kind: "expired" | "disabled" | "rateLimited" | "unavailable" };
