"use server";

import { redirect } from "next/navigation";
import { AccountApiError } from "../../lib/server/account-api";
import { sellerSession } from "../../lib/server/account-session";

type SellerActionState = { message?: string };
const unavailable = "A área do vendedor está indisponível. Tente novamente.";

export async function loginSellerAction(_state: SellerActionState, form: FormData): Promise<SellerActionState> {
  const name = form.get("name");
  const password = form.get("password");
  if (typeof name !== "string" || typeof password !== "string" || !name.trim() || !password) {
    return { message: "Informe seu nome e sua senha." };
  }

  try {
    await sellerSession.start(name.trim(), password);
  } catch (error) {
    if (error instanceof AccountApiError) {
      if (error.status === 401 || error.status === 422) return { message: "Nome ou senha inválidos." };
      if (error.status === 429) return { message: "Muitas tentativas. Aguarde alguns minutos e tente novamente." };
    }
    return { message: unavailable };
  }

  redirect("/seller");
}

export async function logoutSellerAction(_state: SellerActionState, _form: FormData): Promise<SellerActionState> {
  try {
    await sellerSession.end();
  } catch {
    return { message: unavailable };
  }
  redirect("/seller/login");
}
