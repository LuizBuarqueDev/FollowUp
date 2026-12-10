import { ConnectionPanel } from "./connection-panel";

export default function Home() {
  return (
    <div className="shell">
      <header className="site-header">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <span>FollowUp</span>
        </div>
      </header>

      <main className="connection-layout">
        <div className="intro">
          <h1>Conecte seu<br className="desktop-break" /> WhatsApp</h1>
          <p>Vincule seu número para usar o FollowUp.</p>

          <ol className="steps">
            <li>Abra o WhatsApp no celular.</li>
            <li>Toque em <strong>Aparelhos conectados</strong>.</li>
            <li>Toque em <strong>Conectar um aparelho</strong> e escaneie o código.</li>
          </ol>
        </div>

        <ConnectionPanel />
      </main>
    </div>
  );
}
