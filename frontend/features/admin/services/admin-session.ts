import "server-only";

import { cookies } from "next/headers";

const secure = process.env.NODE_ENV === "production";
const cookieName = secure ? "__Host-followup-admin" : "followup-admin";

export async function readAdminSession() {
  const session = (await cookies()).get(cookieName)?.value;
  return session && /^[A-Za-z0-9_-]{43}$/.test(session) ? session : undefined;
}

export async function setAdminSession(token: string, maxAge: number) {
  (await cookies()).set(cookieName, token, { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge });
}

export async function clearAdminSession() {
  (await cookies()).set(cookieName, "", { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge: 0 });
}
