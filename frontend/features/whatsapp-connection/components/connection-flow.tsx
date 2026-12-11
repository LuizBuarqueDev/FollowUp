"use client";

import { useConnectionLink } from "../hooks/use-connection-link";
import { useConnectionSession } from "../hooks/use-connection-session";
import { ConnectionCard } from "./connection-card";

export function ConnectionFlow() {
  const link = useConnectionLink();

  if (!link?.token) {
    return <ConnectionCard state={{ kind: link ? "missing" : "loading" }} loginOnPreview />;
  }

  return <ConnectionSession key={link.revision} token={link.token} />;
}

function ConnectionSession({ token }: { token: string }) {
  const { state, runAction } = useConnectionSession(token);
  return <ConnectionCard state={state} onAction={runAction} loginOnPreview />;
}
