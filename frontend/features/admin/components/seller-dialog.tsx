"use client";

import { useState, type FormEvent } from "react";
import CheckRounded from "@mui/icons-material/CheckRounded";
import ContentCopyRounded from "@mui/icons-material/ContentCopyRounded";
import KeyOutlined from "@mui/icons-material/KeyOutlined";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import { manageSellerAction } from "../actions";
import type { Seller } from "../admin-types";
import type { SellerOperation } from "./seller-table";

export type SellerSelection = { kind: "create" } | { kind: SellerOperation; seller: Seller };

const copy = {
  create: { title: "Novo vendedor", button: "Cadastrar vendedor", success: "Vendedor cadastrado." },
  disable: { title: "Desativar conta", button: "Desativar", success: "Conta desativada." },
  activate: { title: "Reativar conta", button: "Reativar", success: "Conta reativada." },
  archive: { title: "Excluir conta", button: "Excluir", success: "Exclusão da conta solicitada." },
  generatePassword: { title: "Gerar senha do vendedor", button: "Gerar senha", success: "Senha gerada." },
} as const;

function description(selection: SellerSelection) {
  if (selection.kind === "create") return "Depois do cadastro, use o menu do vendedor para gerar a senha de acesso.";
  const name = selection.seller.name;
  switch (selection.kind) {
    case "disable": return `A conta de ${name} ficará bloqueada e as sessões abertas serão encerradas.`;
    case "activate": return `${name} voltará a ter acesso ao QR Code do WhatsApp.`;
    case "archive": return `A conta de ${name}, a conexão do WhatsApp e os dados de grupo e fila serão apagados definitivamente.`;
    case "generatePassword":
      return selection.seller.has_password
        ? `Uma nova senha para ${name} substituirá a anterior e encerrará as sessões abertas.`
        : `Gere a senha de oito dígitos que ${name} usará para acessar o QR Code.`;
  }
}

export function SellerDialog({ selection, onClose, onSuccess }: {
  selection: SellerSelection;
  onClose: () => void;
  onSuccess: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [password, setPassword] = useState("");
  const [copied, setCopied] = useState(false);
  const text = copy[selection.kind];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || password) return;
    const form = new FormData(event.currentTarget);
    const action = selection.kind === "create"
      ? { kind: selection.kind, name: String(form.get("name") ?? "") }
      : { kind: selection.kind, sellerId: selection.seller.id };

    setPending(true);
    setError("");
    try {
      const result = await manageSellerAction(action);
      if (!result.ok) {
        setError(result.message);
      } else if (result.password) {
        setPassword(result.password);
      } else {
        onSuccess(text.success);
      }
    } catch {
      setError("Não foi possível concluir a operação. Tente novamente.");
    } finally {
      setPending(false);
    }
  }

  async function copyPassword() {
    if (!password) return;
    try {
      await navigator.clipboard.writeText(password);
      setCopied(true);
      setError("");
    } catch {
      setError("Selecione a senha e copie pelo menu do navegador.");
    }
  }

  return (
    <Dialog open onClose={pending ? undefined : onClose} fullWidth maxWidth="xs"
      aria-labelledby="seller-dialog-title">
      <Box component="form" onSubmit={submit} sx={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
        <DialogTitle id="seller-dialog-title">
          {password ? "Senha gerada" : text.title}
        </DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ mb: selection.kind === "create" || password || error ? 2 : 0 }}>
            {password
              ? "Copie a senha antes de fechar. Ela será exibida apenas nesta tela."
              : description(selection)}
          </DialogContentText>
          {selection.kind === "create" && (
            <TextField name="name" label="Nome do vendedor" required autoFocus fullWidth autoComplete="off"
              helperText="O nome será salvo sem acentos e usado no login."
              slotProps={{ htmlInput: { maxLength: 120 } }} />
          )}
          {password && (
            <TextField label="Senha gerada" value={password} autoComplete="off" fullWidth
              slotProps={{ input: { readOnly: true } }} onFocus={(event) => event.target.select()} />
          )}
          {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button type="button" onClick={onClose} disabled={pending}>{password ? "Fechar" : "Cancelar"}</Button>
          {password ? (
            <Button type="button" variant="contained" onClick={copyPassword}
              startIcon={copied ? <CheckRounded /> : <ContentCopyRounded />}>
              {copied ? "Senha copiada" : "Copiar senha"}
            </Button>
          ) : (
            <Button type="submit" variant="contained" loading={pending}
              startIcon={selection.kind === "generatePassword" ? <KeyOutlined /> : undefined}
              color={selection.kind === "archive" ? "error" : "primary"}>{text.button}</Button>
          )}
        </DialogActions>
      </Box>
    </Dialog>
  );
}
