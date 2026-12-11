"use client";

import { useState } from "react";
import CheckRounded from "@mui/icons-material/CheckRounded";
import ContentCopyRounded from "@mui/icons-material/ContentCopyRounded";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import TextField from "@mui/material/TextField";
import type { Seller } from "../admin-types";

export function SellerUuidDialog({ seller, onClose }: {
  seller: Seller;
  onClose: () => void;
}) {
  const [copyStatus, setCopyStatus] = useState<"copied" | "failed" | null>(null);

  async function copyUuid() {
    try {
      await navigator.clipboard.writeText(seller.id);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("failed");
    }
  }

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs" aria-labelledby="seller-uuid-title">
      <DialogTitle id="seller-uuid-title">UUID do vendedor</DialogTitle>
      <DialogContent>
        <DialogContentText sx={{ mb: 2, overflowWrap: "anywhere" }}>{seller.name}</DialogContentText>
        <TextField value={seller.id} fullWidth multiline autoComplete="off"
          onFocus={(event) => event.target.select()}
          slotProps={{
            input: { readOnly: true, sx: { fontFamily: "monospace", fontSize: "0.875rem", overflowWrap: "anywhere" } },
            htmlInput: { "aria-label": "UUID" },
          }} />
        {copyStatus === "failed" && (
          <Alert severity="error" sx={{ mt: 2 }}>Selecione o UUID e copie pelo navegador.</Alert>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Fechar</Button>
        <Button variant="contained" onClick={copyUuid} aria-live="polite"
          startIcon={copyStatus === "copied" ? <CheckRounded /> : <ContentCopyRounded />}>
          {copyStatus === "copied" ? "UUID copiado" : "Copiar UUID"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
