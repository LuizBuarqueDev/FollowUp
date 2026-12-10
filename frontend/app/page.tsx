import { SiteHeader } from "../components/site-header";
import { ConnectionFlow } from "../features/whatsapp-connection/components/connection-flow";
import { ConnectionInstructions } from "../features/whatsapp-connection/components/connection-instructions";
import styles from "./page.module.css";

export default function Home() {
  return (
    <div className={styles.shell}>
      <SiteHeader />
      <main className={styles.main}>
        <ConnectionInstructions />
        <ConnectionFlow />
      </main>
    </div>
  );
}
