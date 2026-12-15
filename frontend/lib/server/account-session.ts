import "server-only";

import { cookies } from "next/headers";
import { AccountApiError, accountRequest } from "./account-api";

const secure = process.env.NODE_ENV === "production";
const cookieOptions = { httpOnly: true, secure, sameSite: "lax", path: "/" } as const;

function accountSession(account: "admin" | "seller") {
  const name = `${secure ? "__Host-" : ""}followup-${account}`;

  async function read() {
    const token = (await cookies()).get(name)?.value;
    return token && /^[A-Za-z0-9_-]{43}$/.test(token) ? token : undefined;
  }

  async function clear() {
    (await cookies()).set(name, "", { ...cookieOptions, maxAge: 0 });
  }

  return {
    read,
    clear,
    async start(identifier: string, password: string) {
      const identity = account === "admin" ? { email: identifier } : { name: identifier };
      const session = await accountRequest<{ session_token: string; max_age: number }>(account, "session", {
        method: "POST", body: { ...identity, password },
      });
      (await cookies()).set(name, session.session_token, { ...cookieOptions, maxAge: session.max_age });
    },
    async end() {
      const token = await read();
      if (token) {
        try {
          await accountRequest<void>(account, "session", { method: "DELETE", token });
        } catch (error) {
          if (!(error instanceof AccountApiError && error.status === 401)) throw error;
        }
      }
      await clear();
    },
  };
}

export const adminSession = accountSession("admin");
export const sellerSession = accountSession("seller");
