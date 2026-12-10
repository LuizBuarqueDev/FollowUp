"use client";

import { useState, type MouseEvent } from "react";
import MoreHorizRounded from "@mui/icons-material/MoreHorizRounded";
import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import type { Seller } from "../admin-types";

export type SellerOperation = "disable" | "activate" | "archive" | "issueLink" | "generatePassword";

const statusText = { active: "Ativo", disabled: "Desativado", archived: "Arquivado" } as const;
const connectionText: Record<Seller["connection_status"], string> = {
  idle: "Sem conexão",
  awaiting_scan: "Aguardando QR",
  connected: "Conectado",
  disconnected: "Desconectado",
  error: "Erro",
};
const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "America/Sao_Paulo" });
const desktopCell = { display: { xs: "none", sm: "table-cell" } } as const;

export function SellerTable({ items, onSelect }: {
  items: Seller[];
  onSelect: (operation: SellerOperation, seller: Seller) => void;
}) {
  const [menu, setMenu] = useState<{ anchor: HTMLElement; seller: Seller } | null>(null);

  function openMenu(event: MouseEvent<HTMLButtonElement>, seller: Seller) {
    setMenu({ anchor: event.currentTarget, seller });
  }

  function select(operation: SellerOperation) {
    if (!menu) return;
    onSelect(operation, menu.seller);
    setMenu(null);
  }

  if (items.length === 0) {
    return (
      <Box sx={{ borderTop: 1, borderColor: "divider", py: 7, px: 2, textAlign: "center" }}>
        <Typography component="p" sx={{ fontWeight: 700 }}>Nenhuma conta nesta lista</Typography>
        <Typography color="text.secondary" variant="body2" sx={{ mt: 0.75 }}>Escolha outro filtro ou cadastre um vendedor.</Typography>
      </Box>
    );
  }

  const active = menu?.seller.status === "active";

  return (
    <>
      <TableContainer>
        <Table aria-label="Vendedores" size="small">
          <TableHead sx={{ bgcolor: "background.default" }}>
            <TableRow>
              <TableCell>Vendedor</TableCell>
              <TableCell>Status</TableCell>
              <TableCell sx={desktopCell}>WhatsApp</TableCell>
              <TableCell sx={desktopCell}>Cadastro</TableCell>
              <TableCell align="right">Ações</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {items.map((seller) => (
              <TableRow key={seller.id} hover>
                <TableCell component="th" scope="row" sx={{ py: 1.5, overflowWrap: "anywhere" }}>
                  <Typography variant="body2" sx={{ fontWeight: 650 }}>{seller.name}</Typography>
                  <Typography variant="caption" color="text.secondary" sx={{ display: "block" }}>
                    {seller.username}
                  </Typography>
                  {seller.phone_e164 && <Typography color="text.secondary" variant="caption">{seller.phone_e164}</Typography>}
                </TableCell>
                <TableCell>
                  <Chip size="small" label={statusText[seller.status]} variant="outlined"
                    color={seller.status === "active" ? "success" : "default"} />
                </TableCell>
                <TableCell sx={desktopCell}>{seller.status === "active" ? connectionText[seller.connection_status] : "—"}</TableCell>
                <TableCell sx={desktopCell}>{dateFormat.format(new Date(seller.created_at))}</TableCell>
                <TableCell align="right">
                  {seller.status !== "archived" && (
                    <IconButton aria-label={`Ações de ${seller.name}`} aria-haspopup="menu"
                      aria-expanded={menu?.seller.id === seller.id ? "true" : undefined}
                      onClick={(event) => openMenu(event, seller)}>
                      <MoreHorizRounded />
                    </IconButton>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <Menu anchorEl={menu?.anchor} open={Boolean(menu)} onClose={() => setMenu(null)}>
        <MenuItem onClick={() => select("generatePassword")}>
          {menu?.seller.has_password ? "Gerar nova senha" : "Gerar senha"}
        </MenuItem>
        {active && <MenuItem onClick={() => select("issueLink")}>Gerar link de conexão</MenuItem>}
        {active
          ? <MenuItem onClick={() => select("disable")}>Desativar</MenuItem>
          : <MenuItem onClick={() => select("activate")}>Reativar</MenuItem>}
        <MenuItem sx={{ color: "error.main" }} onClick={() => select("archive")}>Excluir</MenuItem>
      </Menu>
    </>
  );
}
