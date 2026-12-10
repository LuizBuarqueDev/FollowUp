import { AccountLoginForm } from "../../../components/account-login-form";
import { loginSellerAction } from "../../../features/seller-account/actions";

export default function SellerLoginPage() {
  return <AccountLoginForm account="seller" loginAction={loginSellerAction} />;
}
