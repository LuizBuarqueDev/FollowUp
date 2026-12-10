import styles from "./connection-instructions.module.css";

export function ConnectionInstructions() {
  return (
    <div className={styles.intro}>
      <h1>Conecte seu<br className={styles.desktopBreak} /> WhatsApp</h1>
      <p>Vincule seu número para usar o FollowUp.</p>

      <ol className={styles.steps}>
        <li>Abra o WhatsApp no celular.</li>
        <li>Toque em <strong>Aparelhos conectados</strong>.</li>
        <li>Toque em <strong>Conectar um aparelho</strong> e escaneie o código.</li>
      </ol>
    </div>
  );
}
