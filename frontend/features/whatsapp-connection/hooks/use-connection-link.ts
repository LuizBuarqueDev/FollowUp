import { useEffect, useState } from "react";

type ConnectionLink = {
  token: string | null;
  revision: number;
};

export function useConnectionLink() {
  const [link, setLink] = useState<ConnectionLink>();

  useEffect(() => {
    function readLink() {
      const url = new URL(window.location.href);
      const fragment = new URLSearchParams(url.hash.slice(1));
      if (!fragment.has("token")) {
        setLink((previous) => previous ?? { token: null, revision: 0 });
        return;
      }

      const token = fragment.get("token") || null;
      url.hash = "";
      window.history.replaceState(window.history.state, "", url);
      setLink((previous) => ({ token, revision: (previous?.revision ?? 0) + 1 }));
    }

    readLink();
    window.addEventListener("hashchange", readLink);
    return () => window.removeEventListener("hashchange", readLink);
  }, []);

  return link;
}
