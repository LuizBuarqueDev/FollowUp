import { useEffect, useState } from "react";
import type { ConnectionAction, ConnectionResult } from "../connection-types";
import { requestConnection } from "../services/connection-service";

const pollInterval = 3_000;
const requestTimeout = 10_000;
const waitingForQr: ConnectionResult = {
  kind: "connection",
  connection: { status: "awaiting_scan", qr: null },
};

export function useConnectionSession(linkToken?: string) {
  const [state, setState] = useState<ConnectionResult | { kind: "loading" }>({ kind: "loading" });
  const [operation, setOperation] = useState<{ action: ConnectionAction }>({
    action: linkToken ? "refresh" : "connect",
  });

  useEffect(() => {
    let active = true;
    let scheduled: ReturnType<typeof setTimeout> | undefined;
    let qrExpiration: ReturnType<typeof setTimeout> | undefined;
    let pending: AbortController | undefined;

    async function check(action: ConnectionAction) {
      const controller = new AbortController();
      pending = controller;
      const timeout = setTimeout(() => controller.abort(), requestTimeout);
      let result: ConnectionResult;
      try {
        result = await requestConnection(action, controller.signal, linkToken);
      } catch {
        result = { kind: "unavailable" };
      } finally {
        clearTimeout(timeout);
        pending = undefined;
      }

      if (!active) return;
      clearTimeout(qrExpiration);
      if (result.kind !== "connection" || result.connection.status !== "awaiting_scan") {
        setState(result);
        return;
      }

      const qr = result.connection.qr;
      const remaining = qr ? qr.expiresAt - Date.now() : 0;
      const validQr = remaining > 0 ? qr : null;
      setState(validQr ? result : waitingForQr);

      if (validQr) {
        qrExpiration = setTimeout(() => setState(waitingForQr), remaining);
      }

      const delay = validQr ? Math.min(pollInterval, remaining) : pollInterval;
      scheduled = setTimeout(() => {
        const hasValidQr = validQr && validQr.expiresAt > Date.now();
        void check(hasValidQr ? "refresh" : "connect");
      }, delay);
    }

    void check(operation.action);
    return () => {
      active = false;
      clearTimeout(scheduled);
      clearTimeout(qrExpiration);
      pending?.abort();
    };
  }, [linkToken, operation]);

  function runAction(action: ConnectionAction) {
    setState({ kind: "loading" });
    setOperation({ action });
  }

  return { state, runAction };
}
