"use client";

import { useEffect, useState } from "react";
import { requestConnection, type ConnectionMethod, type ConnectionResult } from "./connection-api";

const pollInterval = 3_000;
const requestTimeout = 10_000;

type PanelState = ConnectionResult | { kind: "loading" | "missing" };

export function ConnectionPanel() {
  const [access, setAccess] = useState<{ token: string | null; revision: number }>();

  useEffect(() => {
    function readLink() {
      const url = new URL(window.location.href);
      const fragment = new URLSearchParams(url.hash.slice(1));
      if (!fragment.has("token")) {
        setAccess((previous) => previous ?? { token: null, revision: 0 });
        return;
      }

      const token = fragment.get("token") || null;
      url.hash = "";
      window.history.replaceState(window.history.state, "", url);
      setAccess((previous) => ({ token, revision: (previous?.revision ?? 0) + 1 }));
    }

    readLink();
    window.addEventListener("hashchange", readLink);
    return () => window.removeEventListener("hashchange", readLink);
  }, []);

  if (!access?.token) {
    return <Panel state={{ kind: access ? "missing" : "loading" }} />;
  }

  return <ConnectionSession key={access.revision} token={access.token} />;
}

function ConnectionSession({ token }: { token: string }) {
  const [state, setState] = useState<PanelState>({ kind: "loading" });
  const [operation, setOperation] = useState<{ method: ConnectionMethod }>({ method: "GET" });

  useEffect(() => {
    let active = true;
    let scheduled: ReturnType<typeof setTimeout> | undefined;
    let qrExpiration: ReturnType<typeof setTimeout> | undefined;
    let pending: AbortController | undefined;

    async function check(method: ConnectionMethod) {
      const controller = new AbortController();
      pending = controller;
      const timeout = setTimeout(() => controller.abort(), requestTimeout);
      let result: ConnectionResult;
      try {
        result = await requestConnection(method, token, controller.signal);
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
      const awaitingQr: PanelState = { kind: "connection", connection: { status: "awaiting_scan", qr: null } };
      setState(validQr ? result : awaitingQr);
      if (validQr) {
        qrExpiration = setTimeout(() => setState(awaitingQr), remaining);
      }

      const delay = validQr ? Math.min(pollInterval, remaining) : pollInterval;
      scheduled = setTimeout(() => {
        const hasValidQr = validQr && validQr.expiresAt > Date.now();
        void check(hasValidQr ? "GET" : "POST");
      }, delay);
    }

    void check(operation.method);
    return () => {
      active = false;
      clearTimeout(scheduled);
      clearTimeout(qrExpiration);
      pending?.abort();
    };
  }, [token, operation]);

  return <Panel state={state} onRequest={(method) => {
    setState({ kind: "loading" });
    setOperation({ method });
  }} />;
}

const messages = {
  missing: ["Abra seu link de conexão", "Use o link individual enviado pela administração do FollowUp."],
  loading: ["Verificando acesso", "Aguarde um instante."],
  expired: ["Link inválido ou expirado", "Peça à administração do FollowUp um novo link de conexão."],
  disabled: ["Acesso desativado", "Entre em contato com a administração do FollowUp."],
  unavailable: ["Conexão indisponível", "Não foi possível consultar o FollowUp. Tente novamente."],
  rateLimited: ["Muitas tentativas", "Aguarde alguns instantes antes de tentar novamente."],
  idle: ["Pronto para conectar", "Gere o código e use o celular para escaneá-lo."],
  awaiting_scan: ["Escaneie o QR Code", "Aguardando a confirmação do WhatsApp."],
  connected: ["WhatsApp conectado", "Seu número está vinculado. Você já pode fechar esta página."],
  disconnected: ["WhatsApp desconectado", "Gere um novo código para reconectar seu número."],
  error: ["A conexão falhou", "Tente gerar o código novamente."],
} as const;

function Panel({ state, onRequest }: {
  state: PanelState;
  onRequest?: (method: ConnectionMethod) => void;
}) {
  const connection = state.kind === "connection" ? state.connection : null;
  const status = state.kind === "connection" ? state.connection.status : state.kind;
  const [title, description] = messages[status];
  const qr = connection?.qr;
  const waiting = status === "awaiting_scan" && !qr;
  const action = status === "idle" ? "Gerar QR Code"
    : status === "disconnected" ? "Reconectar WhatsApp"
    : status === "error" || status === "unavailable" || status === "rateLimited" ? "Tentar novamente"
    : null;

  return (
    <section className="panel" aria-labelledby="panel-title">
      <div className={`qr-frame ${qr ? "has-qr" : ""}`}>
        {qr ? (
          // QR images are temporary PNG data URLs supplied by the API.
          <img className="qr-image" src={qr.image} alt="QR Code para conectar o WhatsApp" />
        ) : (
          <span className={`panel-icon ${status === "connected" ? "success" : ""}`} aria-hidden="true">
            {status === "connected" ? "✓" : <span className="scan-icon" />}
          </span>
        )}
      </div>

      <div className="panel-copy" role="status" aria-live="polite" aria-atomic="true">
        <h2 id="panel-title">{waiting ? "Preparando o QR Code" : title}</h2>
        <p>{waiting ? "O código aparecerá aqui assim que estiver disponível." : description}</p>
      </div>

      {action && onRequest && (
        <button type="button" onClick={() => onRequest(
          status === "idle" || status === "disconnected" || status === "error" ? "POST" : "GET",
        )}>
          {action}
        </button>
      )}
    </section>
  );
}
