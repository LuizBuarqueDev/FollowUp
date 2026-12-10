"use client";

import { useActionState } from "react";
import LinkRounded from "@mui/icons-material/LinkRounded";
import LogoutRounded from "@mui/icons-material/LogoutRounded";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Container from "@mui/material/Container";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { AccountBrand } from "../../../components/account-brand";
import { issueSellerLinkAction, logoutSellerAction } from "../actions";

export function SellerPortal({ name }: { name?: string }) {
  const [link, issue, issuing] = useActionState(issueSellerLinkAction, {});
  const [session, logout, exiting] = useActionState(logoutSellerAction, {});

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
            <Typography variant="h1" component="h1">Conexão do WhatsApp</Typography>
            {name && <Typography color="text.secondary" sx={{ mt: 1, overflowWrap: "anywhere" }}>Olá, {name}.</Typography>}
          </Box>
          {session.message && <Alert severity="error">{session.message}</Alert>}
          {name ? (
            <Paper variant="outlined" sx={{ p: { xs: 2.5, sm: 4 }, borderRadius: 2 }}>
              <Stack spacing={2}>
                <Typography variant="h2">Link de conexão</Typography>
                <Typography color="text.secondary">
                  Gere um link para conectar ou reconectar seu número. Cada link vale por 30 minutos e substitui o anterior.
                </Typography>
                {link.message && <Alert severity="error">{link.message}</Alert>}
                {link.link && (
                  <TextField label="Seu link de conexão" value={link.link} fullWidth
                    slotProps={{ input: { readOnly: true } }} onFocus={(event) => event.target.select()} />
                )}
                <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
                  {link.link && !issuing && <Button variant="contained" href={link.link}>Abrir conexão</Button>}
                  <form action={issue}>
                    <Button variant={link.link ? "outlined" : "contained"} fullWidth
                      type="submit" startIcon={<LinkRounded />} loading={issuing}>
                      {link.link ? "Gerar novo link" : "Gerar link de conexão"}
                    </Button>
                  </form>
                </Stack>
              </Stack>
            </Paper>
          ) : <Alert severity="error">Não foi possível carregar sua conta. Atualize a página para tentar novamente.</Alert>}
        </Stack>
      </Container>
    </>
  );
}
