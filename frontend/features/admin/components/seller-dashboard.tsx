"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import AddRounded from "@mui/icons-material/AddRounded";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Paper from "@mui/material/Paper";
import Snackbar from "@mui/material/Snackbar";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { sellerFilters, type Seller, type SellerFilter } from "../admin-types";
import { SellerDialog, type SellerSelection } from "./seller-dialog";
import { SellerTable } from "./seller-table";

const labels: Record<SellerFilter, string> = {
  operational: "Em operação",
  active: "Ativos",
  disabled: "Desativados",
  archived: "Arquivados",
};

function pageHref(status: SellerFilter, page = 1) {
  return `/admin?status=${status}&page=${page}`;
}

export function SellerDashboard({ items, total, status, page, lastPage }: {
  items: Seller[];
  total: number;
  status: SellerFilter;
  page: number;
  lastPage: number;
}) {
  const router = useRouter();
  const [selection, setSelection] = useState<SellerSelection | null>(null);
  const [notice, setNotice] = useState("");

  function completed(message: string) {
    if (selection?.kind === "create" && (status === "disabled" || status === "archived" || page > 1)) {
      router.push(pageHref("operational"));
    }
    setSelection(null);
    setNotice(message);
  }

  return (
    <Stack spacing={3}>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}
        sx={{ justifyContent: "space-between", alignItems: { xs: "flex-start", sm: "center" } }}>
        <Box>
          <Typography variant="h1" component="h1">Vendedores</Typography>
          <Typography color="text.secondary" sx={{ mt: 0.75 }}>Gerencie contas e senhas de acesso ao QR Code do WhatsApp.</Typography>
        </Box>
        <Button variant="contained" size="large" startIcon={<AddRounded />}
          onClick={() => setSelection({ kind: "create" })}>Novo vendedor</Button>
      </Stack>

      <Paper variant="outlined" sx={{ borderRadius: 2, overflow: "hidden" }}>
        <Stack direction={{ xs: "column", md: "row" }} spacing={1.5}
          sx={{ justifyContent: "space-between", alignItems: { xs: "flex-start", md: "center" }, px: 2, py: 1.5 }}>
          <Stack component="nav" aria-label="Filtrar vendedores" direction="row" useFlexGap
            sx={{ flexWrap: "wrap", gap: 0.75 }}>
            {sellerFilters.map((filter) => (
              <Button key={filter} component={Link} href={pageHref(filter)}
                aria-current={filter === status ? "page" : undefined}
                variant={filter === status ? "contained" : "text"} size="small">{labels[filter]}</Button>
            ))}
          </Stack>
          <Typography color="text.secondary" variant="body2">{total} {total === 1 ? "conta" : "contas"}</Typography>
        </Stack>

        <SellerTable items={items} onSelect={(kind, seller) => setSelection({ kind, seller })} />

        {lastPage > 1 && (
          <Stack direction="row" spacing={2} sx={{ alignItems: "center", justifyContent: "flex-end", p: 1.5 }}>
            {page > 1 && <Button component={Link} href={pageHref(status, page - 1)}>Anterior</Button>}
            <Typography color="text.secondary" variant="body2">Página {page} de {lastPage}</Typography>
            {page < lastPage && <Button component={Link} href={pageHref(status, page + 1)}>Próxima</Button>}
          </Stack>
        )}
      </Paper>

      {selection && <SellerDialog selection={selection} onClose={() => setSelection(null)} onSuccess={completed} />}
      <Snackbar open={Boolean(notice)} autoHideDuration={4500} onClose={() => setNotice("")}>
        <Alert severity="success" onClose={() => setNotice("")}>{notice}</Alert>
      </Snackbar>
    </Stack>
  );
}
