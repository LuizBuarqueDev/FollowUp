import { redirect } from "next/navigation";
import { SellerPortal } from "../../features/seller-account/components/seller-portal";
import { AccountApiError, accountRequest } from "../../lib/server/account-api";
import { sellerSession } from "../../lib/server/account-session";

export default async function SellerPage() {
  const token = await sellerSession.read();
  if (!token) redirect("/seller/login");

  let name: string;
  try {
    ({ name } = await accountRequest<{ name: string }>("seller", "session", { token }));
  } catch (error) {
    if (error instanceof AccountApiError && error.status === 401) redirect("/seller/login");
    return <SellerPortal />;
  }

  return <SellerPortal name={name} />;
}
