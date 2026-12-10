"use client";

import { useState, type FormEvent } from "react";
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
  archive: { title: "Excluir conta", button: "Excluir", success: "Conta excluída da lista operacional." },
  issueLink: { title: "Gerar link de conexão", button: "Gerar link", success: "Link gerado." },
} as const;

function description(selection: SellerSelection) {
  if (selection.kind === "create") return "Depois do cadastro, gere o link para o vendedor conectar o WhatsApp.";
  const name = selection.seller.name;
  switch (selection.kind) {
    case "disable": return `A conta de ${name} ficará bloqueada e seus links serão revogados. Você pode reativá-la depois.`;
    case "activate": return `A conta de ${name} voltará a ter acesso. Gere um novo link se o vendedor precisar conectar o WhatsApp.`;
    case "archive": return `A conta de ${name} será arquivada. O acesso será cortado, e o histórico será preservado.`;
    case "issueLink": return `O link de ${name} será válido por 30 minutos e revogará o link anterior.`;
  }
}

export function SellerDialog({ selection, onClose, onSuccess }: {
  selection: SellerSelection;
  onClose: () => void;
  onSuccess: (message: string) => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [link, setLink] = useState("");
  const [copied, setCopied] = useState(false);
  const text = copy[selection.kind];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || link) return;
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
      } else if (result.link) {
        setLink(result.link);
      } else {
        onSuccess(text.success);
      }
    } catch {
      setError("Não foi possível concluir a operação. Tente novamente.");
    } finally {
      setPending(false);
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setError("");
    } catch {
      setError("Selecione o link e copie pelo menu do navegador.");
    }
  }

  return (
    <Dialog open onClose={pending ? undefined : onClose} fullWidth maxWidth="xs"
      aria-labelledby="seller-dialog-title">
      <Box component="form" onSubmit={submit} sx={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
        <DialogTitle id="seller-dialog-title">{link ? "Link de conexão" : text.title}</DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ mb: selection.kind === "create" || link || error ? 2 : 0 }}>
            {link ? "Compartilhe este link em particular com o vendedor." : description(selection)}
          </DialogContentText>
          {selection.kind === "create" && (
            <TextField name="name" label="Nome do vendedor" required autoFocus fullWidth autoComplete="off"
              slotProps={{ htmlInput: { maxLength: 120 } }} />
          )}
          {link && (
            <TextField label="Link temporário" value={link} fullWidth
              slotProps={{ input: { readOnly: true } }} onFocus={(event) => event.target.select()} />
          )}
          {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2 }}>
          <Button type="button" onClick={onClose} disabled={pending}>{link ? "Fechar" : "Cancelar"}</Button>
          {link ? (
            <Button type="button" variant="contained" onClick={copyLink}>{copied ? "Link copiado" : "Copiar link"}</Button>
          ) : (
            <Button type="submit" variant="contained" loading={pending}
              color={selection.kind === "archive" ? "error" : "primary"}>{text.button}</Button>
          )}
        </DialogActions>
      </Box>
    </Dialog>
  );
}
