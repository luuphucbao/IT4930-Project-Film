import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import mysql from "mysql2/promise";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const projectRoot = path.resolve(__dirname, "..");
for (const envFile of [".env.local", ".env"]) {
  const fullPath = path.join(projectRoot, envFile);
  if (fs.existsSync(fullPath) && typeof process.loadEnvFile === "function") {
    try {
      process.loadEnvFile(fullPath);
    } catch {
      // Ignore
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
    ssl: enableSsl ? { rejectUnauthorized: false } : undefined,
  };
}

async function runSeed() {
  const cfg = parseMysqlConfig();
  const conn = await mysql.createConnection({
    ...cfg,
    multipleStatements: true,
    charset: "utf8mb4",
  });

  console.log(`Running MySQL database seed on "${cfg.database}"...`);

  const seedPath = path.join(__dirname, "seed.sql");
  const sql = fs.readFileSync(seedPath, "utf-8");
  let inTransaction = false;

  try {
    await conn.beginTransaction();
    inTransaction = true;
    await conn.query(sql);
    await conn.commit();
    inTransaction = false;

    console.log("Seed data inserted successfully!");
  } catch (err) {
    if (inTransaction) {
      await conn.rollback();
    }
    console.error("Failed to seed database:", err);
    throw err;
  } finally {
    await conn.end();
  }
}

runSeed().catch((err) => {
  console.error("Fatal seed error:", err.message);
  process.exit(1);
});
