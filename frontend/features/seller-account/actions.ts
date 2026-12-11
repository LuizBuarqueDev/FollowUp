"use server";

import { redirect } from "next/navigation";
import { AccountApiError, accountRequest } from "../../lib/server/account-api";
import { sellerSession } from "../../lib/server/account-session";

type SellerActionState = { message?: string; link?: string };
const unavailable = "A área do vendedor está indisponível. Tente novamente.";

export async function loginSellerAction(_state: SellerActionState, form: FormData): Promise<SellerActionState> {
  const username = form.get("username");
  const password = form.get("password");
  if (typeof username !== "string" || typeof password !== "string" || !username.trim() || !password) {
    return { message: "Informe seu usuário e sua senha." };
  }

  try {
    const session = await accountRequest<{ session_token: string; max_age: number }>("seller", "session", {
      method: "POST", body: { username: username.trim(), password },
    });
    await sellerSession.set(session.session_token, session.max_age);
  } catch (error) {
    if (error instanceof AccountApiError) {
      if (error.status === 401 || error.status === 422) return { message: "Usuário ou senha inválidos." };
      if (error.status === 429) return { message: "Muitas tentativas. Aguarde alguns minutos e tente novamente." };
    }
    return { message: unavailable };
  }

  redirect("/seller");
}

export async function logoutSellerAction(_state: SellerActionState, _form: FormData): Promise<SellerActionState> {
  const token = await sellerSession.read();
  if (token) {
    try {
      await accountRequest<void>("seller", "session", { method: "DELETE", token });
    } catch (error) {
      if (!(error instanceof AccountApiError && error.status === 401)) return { message: unavailable };
    }
  }
  await sellerSession.clear();
  redirect("/seller/login");
}

export async function issueSellerLinkAction(_state: SellerActionState, _form: FormData): Promise<SellerActionState> {
  const token = await sellerSession.read();
  if (!token) redirect("/seller/login");

  try {
    const result = await accountRequest<{ url: string }>("seller", "connection-link", {
      method: "POST", token,
    });
    return { link: result.url };
  } catch (error) {
    if (error instanceof AccountApiError && error.status === 401) {
      await sellerSession.clear();
      redirect("/seller/login");
    }
    return { message: "Não foi possível gerar o link. Tente novamente." };
  }
}
