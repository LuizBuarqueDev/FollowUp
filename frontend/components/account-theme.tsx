"use client";

import type { ReactNode } from "react";
import { createTheme, ThemeProvider } from "@mui/material/styles";

const theme = createTheme({
  palette: {
    primary: { main: "#185f46", dark: "#134d3a", light: "#e5f3eb" },
    text: { primary: "#14271f", secondary: "#4e6358" },
    background: { default: "#f5f7f4", paper: "#fff" },
    divider: "#d8e2da",
  },
  typography: {
    fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    h1: { fontSize: "clamp(2rem, 4vw, 3rem)", fontWeight: 740, letterSpacing: "-0.045em" },
    h2: { fontSize: "1.375rem", fontWeight: 700, letterSpacing: "-0.02em" },
    button: { textTransform: "none", fontWeight: 650 },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiButton: { defaultProps: { disableElevation: true } },
    MuiPaper: { defaultProps: { elevation: 0 } },
  },
});

export function AccountTheme({ children }: { children: ReactNode }) {
  return <ThemeProvider theme={theme}>{children}</ThemeProvider>;
}
