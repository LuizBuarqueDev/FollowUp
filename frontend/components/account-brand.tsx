import AdminPanelSettingsOutlined from "@mui/icons-material/AdminPanelSettingsOutlined";
import WhatsApp from "@mui/icons-material/WhatsApp";
import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

export function AccountBrand({ admin = false }: { admin?: boolean }) {
  return (
    <Stack direction="row" spacing={1.25} sx={{ alignItems: "center" }}>
      <Box sx={{
        display: "grid", placeItems: "center", width: 40, height: 40,
        bgcolor: "primary.main", color: "white", borderRadius: 1.25,
      }}>
        {admin ? <AdminPanelSettingsOutlined fontSize="small" /> : <WhatsApp fontSize="small" />}
      </Box>
      <Typography component="span" sx={{ fontWeight: 750, letterSpacing: "-0.035em" }}>FollowUp</Typography>
    </Stack>
  );
}
