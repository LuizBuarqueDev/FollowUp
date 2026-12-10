import { useId } from "react";
import type { ConnectionAction, ConnectionResult, ConnectionStatus } from "../connection-types";
import styles from "./connection-card.module.css";

type CardState = ConnectionResult | { kind: "loading" | "missing" };
type CardStatus = Exclude<CardState["kind"], "connection"> | ConnectionStatus | "preparingQr";

type CardContent = {
  title: string;
  description: string;
  action?: { label: string; intent: ConnectionAction };
};

const retry = { label: "Tentar novamente", intent: "refresh" } as const;

const content: Record<CardStatus, CardContent> = {
  missing: {
    title: "Abra seu link de conexão",
    description: "Use o link individual enviado pela administração do FollowUp.",
  },
  loading: {
    title: "Verificando acesso",
    description: "Aguarde um instante.",
  },
  expired: {
    title: "Link inválido ou expirado",
    description: "Peça à administração do FollowUp um novo link de conexão.",
  },
  disabled: {
    title: "Acesso desativado",
    description: "Entre em contato com a administração do FollowUp.",
  },
  unavailable: {
    title: "Conexão indisponível",
    description: "Não foi possível consultar o FollowUp. Tente novamente.",
    action: retry,
  },
  rateLimited: {
    title: "Muitas tentativas",
    description: "Aguarde alguns instantes antes de tentar novamente.",
    action: retry,
  },
  idle: {
    title: "Pronto para conectar",
    description: "Gere o código e use o celular para escaneá-lo.",
    action: { label: "Gerar QR Code", intent: "connect" },
  },
  preparingQr: {
    title: "Preparando o QR Code",
    description: "O código aparecerá aqui assim que estiver disponível.",
  },
  awaiting_scan: {
    title: "Escaneie o QR Code",
    description: "Aguardando a confirmação do WhatsApp.",
  },
  connected: {
    title: "WhatsApp conectado",
    description: "Seu número está vinculado. Você já pode fechar esta página.",
  },
  disconnected: {
    title: "WhatsApp desconectado",
    description: "Gere um novo código para reconectar seu número.",
    action: { label: "Reconectar WhatsApp", intent: "connect" },
  },
  error: {
    title: "A conexão falhou",
    description: "Tente gerar o código novamente.",
    action: { label: retry.label, intent: "connect" },
  },
};

export function ConnectionCard({ state, onAction }: {
  state: CardState;
  onAction?: (action: ConnectionAction) => void;
}) {
  const titleId = useId();
  const qrImage = state.kind === "connection" ? state.connection.qr?.image : undefined;
  const status = state.kind === "connection" ? state.connection.status : state.kind;
  const displayStatus = status === "awaiting_scan" && !qrImage ? "preparingQr" : status;
  const { title, description, action } = content[displayStatus];

  return (
    <section className={styles.card} aria-labelledby={titleId}>
      <ConnectionPreview qrImage={qrImage} connected={status === "connected"} />

      <div className={styles.copy} role="status" aria-live="polite" aria-atomic="true">
        <h2 id={titleId}>{title}</h2>
        <p>{description}</p>
      </div>

      {action && onAction && (
        <button type="button" className={styles.action} onClick={() => onAction(action.intent)}>
          {action.label}
        </button>
      )}
    </section>
  );
}

function ConnectionPreview({ qrImage, connected }: { qrImage?: string; connected: boolean }) {
  return (
    <div className={styles.preview} data-has-qr={Boolean(qrImage)}>
      {qrImage ? (
        <img className={styles.qrImage} src={qrImage} alt="QR Code para conectar o WhatsApp" />
      ) : (
        <span className={styles.icon} data-connected={connected} aria-hidden="true">
          {connected ? "✓" : <span className={styles.scanIcon} />}
        </span>
      )}
    </div>
  );
}
