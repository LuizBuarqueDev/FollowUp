import { AccountApiError, accountRequest } from "../../../lib/server/account-api";
import { sellerSession } from "../../../lib/server/account-session";

const headers = { "Cache-Control": "private, no-store" };

async function connection(method: "GET" | "POST") {
  const token = await sellerSession.read();
  if (!token) return Response.json({ detail: "Authentication required" }, { status: 401, headers });

  try {
    const result = await accountRequest<unknown>("seller", "connection", { method, token });
    return Response.json(result, { headers });
  } catch (error) {
    const status = error instanceof AccountApiError ? error.status : 503;
    return Response.json({ detail: "Connection request failed" }, { status, headers });
  }
}

export function GET() {
  return connection("GET");
}

export function POST(request: Request) {
  if (request.headers.get("X-FollowUp-Request") !== "connection") {
    return Response.json({ detail: "Request forbidden" }, { status: 403, headers });
  }
  return connection("POST");
}
