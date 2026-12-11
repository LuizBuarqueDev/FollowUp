"use client";

import { useActionState, type ReactNode } from "react";
import LogoutRounded from "@mui/icons-material/LogoutRounded";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Container from "@mui/material/Container";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { logoutAction } from "../actions";
import { AccountBrand } from "../../../components/account-brand";

export function AdminFrame({ email, children }: { email?: string; children: ReactNode }) {
  const [state, logout, pending] = useActionState(logoutAction, {});

  return (
    <>
      <Box component="header" sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider" }}>
        <Container maxWidth="lg">
          <Stack direction="row" spacing={2} sx={{ minHeight: 72, alignItems: "center", justifyContent: "space-between" }}>
            <AccountBrand admin />
            <Stack direction="row" spacing={2} sx={{ alignItems: "center", minWidth: 0 }}>
              {email && <Typography color="text.secondary" variant="body2" noWrap
                sx={{ display: { xs: "none", sm: "block" } }}>{email}</Typography>}
              <form action={logout}>
                <Button type="submit" startIcon={<LogoutRounded />} loading={pending}>Sair</Button>
              </form>
            </Stack>
          </Stack>
        </Container>
      </Box>
      <Container component="main" maxWidth="lg" sx={{ py: { xs: 4, md: 6 } }}>
        {state.message && <Alert severity="error" sx={{ mb: 2 }}>{state.message}</Alert>}
        {children}
      </Container>
    </>
  );
}
