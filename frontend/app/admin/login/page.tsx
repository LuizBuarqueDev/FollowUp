import { AccountLoginForm } from "../../../components/account-login-form";
import { loginAction } from "../../../features/admin/actions";

export default function LoginPage() {
  return <AccountLoginForm account="admin" loginAction={loginAction} />;
}
