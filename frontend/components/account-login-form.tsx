"use client";

import { useActionState, useState } from "react";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import InputAdornment from "@mui/material/InputAdornment";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import BadgeOutlined from "@mui/icons-material/BadgeOutlined";
import EmailOutlined from "@mui/icons-material/EmailOutlined";
import LockOutlined from "@mui/icons-material/LockOutlined";
import LoginRounded from "@mui/icons-material/LoginRounded";
import VisibilityOutlined from "@mui/icons-material/VisibilityOutlined";
import VisibilityOffOutlined from "@mui/icons-material/VisibilityOffOutlined";
import { AccountBrand } from "./account-brand";

type LoginState = { message?: string };

export function AccountLoginForm({ account, loginAction }: {
  account: "admin" | "seller";
  loginAction: (state: LoginState, form: FormData) => Promise<LoginState>;
}) {
  const [state, submit, pending] = useActionState(loginAction, {});
  const [showPassword, setShowPassword] = useState(false);
  const admin = account === "admin";

  return (
    <Box component="main" sx={{
      minHeight: "100dvh", display: "grid", placeItems: "center", px: 2, py: 4,
      background: "radial-gradient(ellipse at top, #e3efe6 0%, transparent 66%), #f5f7f4",
    }}>
      <Paper variant="outlined" sx={{ width: "100%", maxWidth: 455, p: { xs: 3, sm: 5 }, borderRadius: 3 }}>
        <Stack spacing={3}>
          <AccountBrand admin={admin} />
          <Box>
            <Typography component="h1" variant="h1">{admin ? "Acesso administrativo" : "Área do vendedor"}</Typography>
            <Typography color="text.secondary" sx={{ mt: 1 }}>
              {admin ? "Entre para gerenciar as contas dos vendedores." : "Entre para acessar o QR Code do WhatsApp."}
            </Typography>
          </Box>

          <Stack component="form" action={submit} spacing={2}>
            <TextField type={admin ? "email" : "text"} name={admin ? "email" : "name"}
              label={admin ? "E-mail" : "Nome do vendedor"} autoComplete="username" required
              slotProps={{
                htmlInput: { maxLength: admin ? 254 : 120, autoCapitalize: "none" },
                input: { startAdornment: (
                  <InputAdornment position="start">
                    {admin ? <EmailOutlined fontSize="small" /> : <BadgeOutlined fontSize="small" />}
                  </InputAdornment>
                ) },
              }} />
            <TextField type={showPassword ? "text" : "password"} name="password" label="Senha"
              autoComplete="current-password" required slotProps={{
                htmlInput: { maxLength: 128 },
                input: {
                  startAdornment: <InputAdornment position="start"><LockOutlined fontSize="small" /></InputAdornment>,
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton edge="end" onClick={() => setShowPassword((visible) => !visible)}
                        aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"} type="button">
                        {showPassword ? <VisibilityOffOutlined /> : <VisibilityOutlined />}
                      </IconButton>
                    </InputAdornment>
                  ),
                },
              }} />
            {state.message && <Alert severity="error">{state.message}</Alert>}
            <Button variant="contained" size="large" type="submit" startIcon={<LoginRounded />} loading={pending}>
              Entrar
            </Button>
          </Stack>
        </Stack>
      </Paper>
    </Box>
  );
}
