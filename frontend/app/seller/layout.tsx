import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppRouterCacheProvider } from "@mui/material-nextjs/v16-appRouter";
import { AccountTheme } from "../../components/account-theme";

export const metadata: Metadata = {
  title: "Área do vendedor | FollowUp",
  robots: { index: false, follow: false },
};

export default function SellerLayout({ children }: { children: ReactNode }) {
  return (
    <AppRouterCacheProvider>
      <AccountTheme>{children}</AccountTheme>
    </AppRouterCacheProvider>
  );
}
