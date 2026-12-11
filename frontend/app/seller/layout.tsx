import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AccountTheme } from "../../components/account-theme";

export const metadata: Metadata = {
  title: "Área do vendedor | FollowUp",
  robots: { index: false, follow: false },
};

export default function SellerLayout({ children }: { children: ReactNode }) {
  return <AccountTheme>{children}</AccountTheme>;
}
