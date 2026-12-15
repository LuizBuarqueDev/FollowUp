import { redirect } from "next/navigation";
import { SellerPortal } from "../../features/seller-account/components/seller-portal";
import { AccountApiError, accountRequest } from "../../lib/server/account-api";
import { sellerSession } from "../../lib/server/account-session";

export default async function SellerPage() {
  const token = await sellerSession.read();
  if (!token) redirect("/seller/login");

  let profile: { name: string; whatsapp_unlinked?: boolean };
  try {
    profile = await accountRequest<typeof profile>("seller", "session", { token });
  } catch (error) {
    if (error instanceof AccountApiError && error.status === 401) redirect("/seller/login");
    return <SellerPortal />;
  }

  return <SellerPortal name={profile.name} whatsappUnlinked={profile.whatsapp_unlinked} />;
}
