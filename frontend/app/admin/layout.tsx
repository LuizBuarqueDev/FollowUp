import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppRouterCacheProvider } from "@mui/material-nextjs/v16-appRouter";
import { AdminTheme } from "../../features/admin/components/admin-theme";

export const metadata: Metadata = {
  title: "Administração | FollowUp",
  robots: { index: false, follow: false },
};

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <AppRouterCacheProvider options={{ enableCssLayer: true }}>
      <AdminTheme>{children}</AdminTheme>
    </AppRouterCacheProvider>
  );
}
