const callback = process.env.FOLLOWUP_EVOLUTION_WEBHOOK_URL ?? "http://backend:8000/internal/v1/webhooks/evolution";
const tokenHeader = "X-FollowUp-Webhook-Token";
const groupJid = /^[0-9]+(?:-[0-9]+)?@g\.us$/;
const scopeTimeout = Number(process.env.FOLLOWUP_EVOLUTION_SCOPE_TIMEOUT_MS ?? 2000);

async function allowsGroupUpsert(prisma, instanceId, instance, key) {
  if (key?.fromMe !== true || typeof key.remoteJid !== "string" || !groupJid.test(key.remoteJid)) {
    return false;
  }

  try {
    const subscription = await prisma.webhook.findUnique({
      where: { instanceId },
      select: { enabled: true, url: true, headers: true },
    });
    const token = subscription?.headers?.[tokenHeader];
    if (subscription?.enabled !== true || subscription.url !== callback || typeof token !== "string" || !/^[0-9a-f]{64}$/.test(token)) {
      return false;
    }

    const result = await fetch(`${callback}/scope`, {
      method: "POST",
      headers: { "Content-Type": "application/json", [tokenHeader]: token },
      body: JSON.stringify({ instance }),
      redirect: "error",
      signal: AbortSignal.timeout(scopeTimeout),
    });
    if (result.status !== 200) {
      if (result.body) await result.body.cancel();
      return false;
    }
    return (await result.json())?.group === key.remoteJid;
  } catch {
    return false;
  }
}

module.exports = { allowsGroupUpsert };
