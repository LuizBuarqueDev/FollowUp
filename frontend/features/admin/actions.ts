"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import type { ActionState } from "./admin-types";
import { AccountApiError, accountRequest } from "../../lib/server/account-api";
import { adminSession } from "../../lib/server/account-session";

const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const unavailable = "O painel está indisponível no momento. Tente novamente.";

export async function loginAction(_state: ActionState, form: FormData): Promise<ActionState> {
  const email = form.get("email");
  const password = form.get("password");
  if (typeof email !== "string" || typeof password !== "string" || !email.trim() || !password) {
    return { message: "Informe seu e-mail e sua senha." };
  }
  try {
    const session = await accountRequest<{ session_token: string; max_age: number }>("admin", "session", {
      method: "POST", body: { email: email.trim(), password },
    });
    await adminSession.set(session.session_token, session.max_age);
  } catch (error) {
    if (error instanceof AccountApiError) {
      if (error.status === 401 || error.status === 422) return { message: "E-mail ou senha inválidos." };
      if (error.status === 429) return { message: "Muitas tentativas. Aguarde alguns minutos e tente novamente." };
    }
    return { message: unavailable };
  }
  redirect("/admin");
}

export async function logoutAction(_state: ActionState, _form: FormData): Promise<ActionState> {
  const token = await adminSession.read();
  if (token) {
    try {
      await accountRequest<void>("admin", "session", { method: "DELETE", token });
    } catch (error) {
      if (!(error instanceof AccountApiError && error.status === 401)) return { message: unavailable };
    }
  }
  await adminSession.clear();
  redirect("/admin/login");
}

type SellerAction =
  | { kind: "create"; name: string }
  | { kind: "disable" | "activate" | "archive" | "issueLink" | "generatePassword"; sellerId: string };

type SellerResult = { ok: true; link?: string; credentials?: { username: string; password: string } }
  | { ok: false; message: string };

export async function manageSellerAction(action: SellerAction): Promise<SellerResult> {
  const token = await adminSession.read();
  if (!token) redirect("/admin/login");

  try {
    if (action?.kind === "create") {
      if (typeof action.name !== "string" || !action.name.trim() || action.name.trim().length > 120) {
        return { ok: false, message: "Informe um nome com até 120 caracteres." };
      }
      await accountRequest<void>("admin", "sellers", { method: "POST", token, body: { name: action.name.trim() } });
    } else {
      if (!action || typeof action.sellerId !== "string" || !uuid.test(action.sellerId)) {
        return { ok: false, message: "Selecione um vendedor válido." };
      }
      const path = `sellers/${action.sellerId}`;
      switch (action.kind) {
        case "generatePassword": {
          const credentials = await accountRequest<{ username: string; password: string }>("admin", `${path}/password`, {
            method: "POST", token,
          });
          revalidatePath("/admin");
          return { ok: true, credentials };
        }
        case "issueLink": {
          const result = await accountRequest<{ url: string }>("admin", `${path}/connection-link`, {
            method: "POST", token, body: {},
          });
          return { ok: true, link: result.url };
        }
        case "archive":
          await accountRequest<void>("admin", path, { method: "DELETE", token });
          break;
        case "activate":
        case "disable":
          await accountRequest<void>("admin", path, {
            method: "PATCH", token, body: { status: action.kind === "activate" ? "active" : "disabled" },
          });
          break;
        default:
          return { ok: false, message: "Operação inválida." };
      }
    }
  } catch (error) {
    if (error instanceof AccountApiError) {
      if (error.status === 401) {
        await adminSession.clear();
        redirect("/admin/login");
      }
      if (error.status === 404 || error.status === 409) {
        revalidatePath("/admin");
        return { ok: false, message: "A conta foi alterada. Confira o status e tente novamente." };
      }
      if (error.status === 422) return { ok: false, message: "Confira os dados e tente novamente." };
      if (error.status === 429) return { ok: false, message: "Aguarde alguns instantes e tente novamente." };
    }
    return { ok: false, message: unavailable };
  }

  revalidatePath("/admin");
  return { ok: true };
}
