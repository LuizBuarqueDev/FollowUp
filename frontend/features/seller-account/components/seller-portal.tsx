"use client";

import { useActionState } from "react";
import LogoutRounded from "@mui/icons-material/LogoutRounded";
import QrCodeScannerRounded from "@mui/icons-material/QrCodeScannerRounded";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Container from "@mui/material/Container";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { AccountBrand } from "../../../components/account-brand";
import { ConnectionCard } from "../../whatsapp-connection/components/connection-card";
import { useConnectionSession } from "../../whatsapp-connection/hooks/use-connection-session";
import { logoutSellerAction, relinkSellerWhatsApp, unlinkSellerWhatsApp } from "../actions";

export function SellerPortal({ name, whatsappUnlinked = false }: { name?: string; whatsappUnlinked?: boolean }) {
  const [session, logout, exiting] = useActionState(logoutSellerAction, {});
  const [whatsapp, updateWhatsApp, updatingWhatsApp] = useActionState(
    whatsappUnlinked ? relinkSellerWhatsApp : unlinkSellerWhatsApp, {},
  );

  return (
    <>
      <Box component="header" sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider" }}>
        <Container maxWidth="md">
          <Stack direction="row" sx={{ minHeight: 72, alignItems: "center", justifyContent: "space-between" }}>
            <AccountBrand />
            <form action={logout}>
              <Button type="submit" startIcon={<LogoutRounded />} loading={exiting}>Sair</Button>
            </form>
          </Stack>
        </Container>
      </Box>
      <Container component="main" maxWidth="sm" sx={{ py: { xs: 4, md: 7 } }}>
        <Stack spacing={3}>
          <Box>
            <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
              <QrCodeScannerRounded color="primary" fontSize="large" />
              <Typography variant="h1" component="h1">Conexão do WhatsApp</Typography>
            </Stack>
            {name && !whatsappUnlinked && (
              <Typography color="text.secondary" sx={{ mt: 1 }}>
                No celular, abra <strong>Aparelhos conectados</strong> no WhatsApp e toque em
                {" "}<strong>Conectar um aparelho</strong> para escanear o código.
              </Typography>
            )}
          </Box>
          {session.message && <Alert severity="error">{session.message}</Alert>}
          {name && !whatsappUnlinked && <SellerConnection />}
          {name ? (
            <Stack spacing={1.5}>
              {whatsapp.message && <Alert severity="error">{whatsapp.message}</Alert>}
              <form action={updateWhatsApp} onSubmit={(event) => {
                if (!whatsappUnlinked && !window.confirm("Desvincular o WhatsApp apaga a fila e o vínculo com o grupo. Sua conta de vendedor continua ativa.")) {
                  event.preventDefault();
                }
              }}>
                <Button type="submit" loading={updatingWhatsApp} color={whatsappUnlinked ? "primary" : "error"}>
                  {whatsappUnlinked ? "Conectar WhatsApp" : "Desvincular WhatsApp"}
                </Button>
              </form>
            </Stack>
          ) :
            <Alert severity="error">Não foi possível carregar sua conta. Atualize a página para tentar novamente.</Alert>}
        </Stack>
      </Container>
    </>
  );
}

function SellerConnection() {
  const { state, runAction } = useConnectionSession();
  return <ConnectionCard state={state} onAction={runAction} signedIn />;
}
