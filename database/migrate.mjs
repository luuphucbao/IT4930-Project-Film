import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import mysql from "mysql2/promise";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Automatically load local .env files if present (Node.js 20+)
const projectRoot = path.resolve(__dirname, "..");
for (const envFile of [".env.local", ".env"]) {
  const fullPath = path.join(projectRoot, envFile);
  if (fs.existsSync(fullPath) && typeof process.loadEnvFile === "function") {
    try {
      process.loadEnvFile(fullPath);
    } catch {
      // Ignored if syntax is non-standard
    }
  }
}

function parseMysqlConfig() {
  const rawUrl = (process.env.DATASOURCE_URL || process.env.DATABASE_URL || "").trim();
  if (!rawUrl) {
    console.error("ERROR: DATASOURCE_URL (or DATABASE_URL) is not set.");
    process.exit(1);
  }

  const parsed = new URL(rawUrl.replace(/^jdbc:/i, ""));
  const host = parsed.hostname || "localhost";
  const port = parsed.port ? Number(parsed.port) : 3306;
  const database = parsed.pathname.replace(/^\/+/, "") || "mycine";
  const user =
    process.env.DATASOURCE_USERNAME !== undefined && process.env.DATASOURCE_USERNAME !== ""
      ? process.env.DATASOURCE_USERNAME
      : decodeURIComponent(parsed.username || "root");
  const password =
    process.env.DATASOURCE_PASSWORD !== undefined
      ? process.env.DATASOURCE_PASSWORD
      : decodeURIComponent(parsed.password || "");
  const createDb = parsed.searchParams.get("createDatabaseIfNotExist") === "true";

  const useSslParam = parsed.searchParams.get("useSSL") ?? parsed.searchParams.get("sslmode");
  const isLocal = host === "localhost" || host === "127.0.0.1";
  const enableSsl =
    useSslParam === "false" || useSslParam === "disable"
      ? false
      : useSslParam === "true" || useSslParam === "require"
      ? true
      : !isLocal;

  return {
    host,
    port,
    user,
    password,
    database,
    createDb,
    ssl: enableSsl ? { rejectUnauthorized: false } : undefined,
  };
}

async function runMigrations() {
  const cfg = parseMysqlConfig();
  console.log(`Starting MySQL migrations for database "${cfg.database}" (${cfg.host}:${cfg.port})...`);

  if (cfg.createDb) {
    const adminConn = await mysql.createConnection({
      host: cfg.host,
      port: cfg.port,
      user: cfg.user,
      password: cfg.password,
      ssl: cfg.ssl,
    });
    try {
      await adminConn.query(
        `CREATE DATABASE IF NOT EXISTS \`${cfg.database.replace(/`/g, "")}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`
      );
    } finally {
      await adminConn.end();
    }
  }

  const conn = await mysql.createConnection({
    host: cfg.host,
    port: cfg.port,
    user: cfg.user,
    password: cfg.password,
    database: cfg.database,
    ssl: cfg.ssl,
    multipleStatements: true,
    charset: "utf8mb4",
  });

  try {
    await conn.query(`
      CREATE TABLE IF NOT EXISTS _migrations (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255) NOT NULL UNIQUE,
        applied_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    `);

    const [appliedRows] = await conn.query("SELECT name FROM _migrations");
    const appliedNames = new Set(appliedRows.map((r) => r.name));

    const migrationsDir = path.join(__dirname, "migrations");
    const files = fs
      .readdirSync(migrationsDir)
      .filter((f) => f.endsWith(".sql"))
      .sort();

    let appliedCount = 0;

    for (const file of files) {
      if (appliedNames.has(file)) {
        console.log(`  - Skipping already applied: ${file}`);
        continue;
      }

      console.log(`  → Applying migration: ${file}...`);
      const filePath = path.join(migrationsDir, file);
      const sql = fs.readFileSync(filePath, "utf-8");

      await conn.query(sql);
      await conn.query("INSERT INTO _migrations (name) VALUES (?)", [file]);
      console.log(`  ✓ Applied: ${file}`);
      appliedCount++;
    }

    console.log(`\nMigration completed! ${appliedCount} migration(s) applied.`);
  } finally {
    await conn.end();
  }
}

runMigrations().catch((err) => {
  console.error("Fatal migration error:", err.message);
  process.exit(1);
});
