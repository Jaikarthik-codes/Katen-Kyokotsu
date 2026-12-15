import styles from "./settings.module.css";

export function DataSection() {
  return (
    <section className={styles.section} aria-labelledby="data-h">
      <h2 id="data-h">Data</h2>
      <div className={styles.row}>
        <a className={styles.linkButton} href="/api/export.json" download>
          Export everything (JSON)
        </a>
        <a className={styles.linkButton} href="/api/export/entries.csv" download>
          Export entries (CSV)
        </a>
      </div>
    </section>
  );
}
