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
import VisibilityOutlined from "@mui/icons-material/VisibilityOutlined";
import VisibilityOffOutlined from "@mui/icons-material/VisibilityOffOutlined";
import { loginAction } from "../actions";
import { AdminBrand } from "./admin-brand";

export function LoginForm() {
  const [state, submit, pending] = useActionState(loginAction, {});
  const [showPassword, setShowPassword] = useState(false);

  return (
    <Box component="main" sx={{
      minHeight: "100dvh", display: "grid", placeItems: "center", px: 2, py: 4,
      background: "radial-gradient(ellipse at top, #e3efe6 0%, transparent 66%), #f5f7f4",
    }}>
      <Paper variant="outlined" sx={{ width: "100%", maxWidth: 455, p: { xs: 3, sm: 5 }, borderRadius: 3 }}>
        <Stack spacing={3}>
          <AdminBrand />
          <Box>
            <Typography component="h1" variant="h1">Acesso administrativo</Typography>
            <Typography color="text.secondary" sx={{ mt: 1 }}>Entre para gerenciar as contas dos vendedores.</Typography>
          </Box>

          <Stack component="form" action={submit} spacing={2}>
            <TextField type="email" name="email" label="E-mail" autoComplete="username" required
              slotProps={{ htmlInput: { maxLength: 254 } }} />
            <TextField type={showPassword ? "text" : "password"} name="password" label="Senha"
              autoComplete="current-password" required slotProps={{
                htmlInput: { maxLength: 128 },
                input: {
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
            <Button variant="contained" size="large" type="submit" loading={pending}>Entrar</Button>
          </Stack>
        </Stack>
      </Paper>
    </Box>
  );
}
