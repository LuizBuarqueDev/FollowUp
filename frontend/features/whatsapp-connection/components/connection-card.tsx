import CheckCircleOutlineRounded from "@mui/icons-material/CheckCircleOutlineRounded";
import QrCode2Rounded from "@mui/icons-material/QrCode2Rounded";
import QrCodeScannerRounded from "@mui/icons-material/QrCodeScannerRounded";
import Link from "next/link";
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
const retryConnection = { label: retry.label, intent: "connect" } as const;

const content: Record<CardStatus, CardContent> = {
  missing: {
    title: "Entre para acessar o QR Code",
    description: "Use seu nome e a senha da sua conta.",
  },
  loading: {
    title: "Verificando acesso",
    description: "Aguarde um instante.",
  },
  expired: {
    title: "Link inválido ou expirado",
    description: "Entre na área do vendedor para voltar a conectar seu WhatsApp.",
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
    action: retryConnection,
  },
};

export function ConnectionCard({ state, onAction, signedIn = false, loginOnPreview = false }: {
  state: CardState;
  onAction?: (action: ConnectionAction) => void;
  signedIn?: boolean;
  loginOnPreview?: boolean;
}) {
  const titleId = useId();
  const qrImage = state.kind === "connection" ? state.connection.qr?.image : undefined;
  const status = state.kind === "connection" ? state.connection.status : state.kind;
  const displayStatus = status === "awaiting_scan" && !qrImage ? "preparingQr" : status;
  const card: CardContent = signedIn && status === "expired"
    ? { title: "Sessão expirada", description: "Entre novamente para continuar." }
    : content[displayStatus];
  const { title, description } = card;
  const action = signedIn && (status === "unavailable" || status === "rateLimited") ? retryConnection : card.action;

  return (
    <section className={styles.card} aria-labelledby={titleId}>
      <ConnectionPreview qrImage={qrImage} connected={status === "connected"} loginOnPreview={loginOnPreview} />

      <div className={styles.copy} role="status" aria-live="polite" aria-atomic="true">
        <h2 id={titleId}>{title}</h2>
        <p>{description}</p>
      </div>

      {(status === "expired" || status === "missing") && <Link href="/seller/login">Entrar na área do vendedor</Link>}
      {action && onAction && (
        <button type="button" className={styles.action} onClick={() => onAction(action.intent)}>
          {action.intent === "connect" && <QrCodeScannerRounded fontSize="small" />}
          {action.label}
        </button>
      )}
    </section>
  );
}

function ConnectionPreview({ qrImage, connected, loginOnPreview }: {
  qrImage?: string;
  connected: boolean;
  loginOnPreview: boolean;
}) {
  const preview = qrImage ? (
    <img className={styles.qrImage} src={qrImage} alt="QR Code para conectar o WhatsApp" />
  ) : (
    <span className={styles.icon} data-connected={connected} aria-hidden="true">
      {connected ? <CheckCircleOutlineRounded fontSize="large" /> : <QrCode2Rounded fontSize="large" />}
    </span>
  );
  const props = { className: styles.preview, "data-has-qr": Boolean(qrImage) };

  if (loginOnPreview) {
    return <Link {...props} href="/seller/login" aria-label="Entrar para acessar o QR Code">{preview}</Link>;
  }
  return <div {...props}>{preview}</div>;
}
