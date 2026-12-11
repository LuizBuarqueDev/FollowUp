import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AccountTheme } from "../../components/account-theme";

export const metadata: Metadata = {
  title: "Administração | FollowUp",
  robots: { index: false, follow: false },
};

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <AccountTheme>{children}</AccountTheme>;
}
