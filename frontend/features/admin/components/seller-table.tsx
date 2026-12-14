"use client";

import { useState, type MouseEvent } from "react";
import ArchiveOutlined from "@mui/icons-material/ArchiveOutlined";
import BlockRounded from "@mui/icons-material/BlockRounded";
import CheckCircleOutlineRounded from "@mui/icons-material/CheckCircleOutlineRounded";
import FingerprintRounded from "@mui/icons-material/FingerprintRounded";
import GroupsOutlined from "@mui/icons-material/GroupsOutlined";
import KeyOutlined from "@mui/icons-material/KeyOutlined";
import MoreHorizRounded from "@mui/icons-material/MoreHorizRounded";
import Box from "@mui/material/Box";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import ListItemIcon from "@mui/material/ListItemIcon";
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
import { SellerUuidDialog } from "./seller-uuid-dialog";

export type SellerOperation = "disable" | "activate" | "archive" | "generatePassword";

const statusText = { active: "Ativo", disabled: "Desativado", archived: "Arquivado" } as const;
const statusIcon = {
  active: <CheckCircleOutlineRounded />,
  disabled: <BlockRounded />,
  archived: <ArchiveOutlined />,
};
const connectionText: Record<Seller["connection_status"], string> = {
  idle: "Sem conexão",
  awaiting_scan: "Aguardando QR",
  connected: "Conectado",
  disconnected: "Desconectado",
  error: "Erro",
};
const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeZone: "America/Sao_Paulo" });
const desktopCell = { display: { xs: "none", sm: "table-cell" } } as const;
const brazilianPhone = /^(\+55)(\d{2})(\d{4,5})(\d{4})$/;

export function SellerTable({ items, onSelect }: {
  items: Seller[];
  onSelect: (operation: SellerOperation, seller: Seller) => void;
}) {
  const [menu, setMenu] = useState<{ anchor: HTMLElement; seller: Seller } | null>(null);
  const [uuidSeller, setUuidSeller] = useState<Seller | null>(null);

  function openMenu(event: MouseEvent<HTMLButtonElement>, seller: Seller) {
    setMenu({ anchor: event.currentTarget, seller });
  }

  function select(operation: SellerOperation) {
    if (!menu) return;
    onSelect(operation, menu.seller);
    setMenu(null);
  }

  function showUuid() {
    if (!menu) return;
    setUuidSeller(menu.seller);
    setMenu(null);
  }

  if (items.length === 0) {
    return (
      <Box sx={{ borderTop: 1, borderColor: "divider", py: 7, px: 2, textAlign: "center" }}>
        <GroupsOutlined sx={{ color: "text.secondary", fontSize: 36, mb: 1 }} />
        <Typography component="p" sx={{ fontWeight: 700 }}>Nenhuma conta nesta lista</Typography>
        <Typography color="text.secondary" variant="body2" sx={{ mt: 0.75 }}>Escolha outro filtro ou cadastre um vendedor.</Typography>
      </Box>
    );
  }

  const active = menu?.seller.status === "active";
  const canManage = menu !== null && menu.seller.status !== "archived";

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
                  {seller.phone_e164 && (
                    <Typography component="div" color="text.secondary" variant="caption">
                      {seller.phone_e164.replace(brazilianPhone, "$1 $2 $3 $4")}
                    </Typography>
                  )}
                  <Typography component="div" color="text.secondary" variant="caption">
                    {seller.created_by_admin_email ? `Criado por ${seller.created_by_admin_email}` : "Autor sem registro"}
                  </Typography>
                </TableCell>
                <TableCell>
                  <Chip size="small" label={statusText[seller.status]} variant="outlined" icon={statusIcon[seller.status]}
                    color={seller.status === "active" ? "success" : "default"} />
                </TableCell>
                <TableCell sx={desktopCell}>{seller.status === "active" ? connectionText[seller.connection_status] : "—"}</TableCell>
                <TableCell sx={desktopCell}>{dateFormat.format(new Date(seller.created_at))}</TableCell>
                <TableCell align="right">
                  <IconButton aria-label={`Ações de ${seller.name}`} aria-haspopup="menu"
                    aria-expanded={menu?.seller.id === seller.id ? "true" : undefined}
                    onClick={(event) => openMenu(event, seller)}>
                    <MoreHorizRounded />
                  </IconButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <Menu anchorEl={menu?.anchor} open={Boolean(menu)} onClose={() => setMenu(null)}>
        <MenuItem onClick={showUuid}>
          <ListItemIcon><FingerprintRounded fontSize="small" /></ListItemIcon>Ver UUID
        </MenuItem>
        {canManage && (
          <MenuItem onClick={() => select("generatePassword")}>
            <ListItemIcon><KeyOutlined fontSize="small" /></ListItemIcon>
            {menu.seller.has_password ? "Gerar nova senha" : "Gerar senha"}
          </MenuItem>
        )}
        {canManage && (active
          ? <MenuItem onClick={() => select("disable")}>
              <ListItemIcon><BlockRounded fontSize="small" /></ListItemIcon>Desativar
            </MenuItem>
          : <MenuItem onClick={() => select("activate")}>
              <ListItemIcon><CheckCircleOutlineRounded fontSize="small" /></ListItemIcon>Reativar
            </MenuItem>)}
        {canManage && (
          <MenuItem sx={{ color: "error.main" }} onClick={() => select("archive")}>
            <ListItemIcon><ArchiveOutlined fontSize="small" color="error" /></ListItemIcon>Excluir
          </MenuItem>
        )}
      </Menu>
      {uuidSeller && <SellerUuidDialog seller={uuidSeller} onClose={() => setUuidSeller(null)} />}
    </>
  );
}
