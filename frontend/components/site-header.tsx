import PersonOutlineRounded from "@mui/icons-material/PersonOutlineRounded";
import Link from "next/link";
import styles from "./site-header.module.css";

export function SiteHeader() {
  return (
    <header className={styles.header}>
      <div className={styles.brand}>
        <span className={styles.mark} aria-hidden="true" />
        <span>FollowUp</span>
      </div>
      <Link href="/seller" className={styles.sellerLink}>
        <PersonOutlineRounded fontSize="small" />
        Área do vendedor
      </Link>
    </header>
  );
}
