import "server-only";

import { cookies } from "next/headers";

const secure = process.env.NODE_ENV === "production";
const cookieOptions = { httpOnly: true, secure, sameSite: "lax", path: "/" } as const;

function accountSession(account: "admin" | "seller") {
  const name = `${secure ? "__Host-" : ""}followup-${account}`;

  return {
    async read() {
      const token = (await cookies()).get(name)?.value;
      return token && /^[A-Za-z0-9_-]{43}$/.test(token) ? token : undefined;
    },
    async set(token: string, maxAge: number) {
      (await cookies()).set(name, token, { ...cookieOptions, maxAge });
    },
    async clear() {
      (await cookies()).set(name, "", { ...cookieOptions, maxAge: 0 });
    },
  };
}

export const adminSession = accountSession("admin");
export const sellerSession = accountSession("seller");
