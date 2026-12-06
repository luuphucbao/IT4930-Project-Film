// ==============================================================================
// lib/db/client.ts
// MySQL Connection Pool & Query Layer for Next.js (mysql2/promise)
// Server-Only Execution with Graceful Offline Degradation
// ==============================================================================

import mysql, {
  type Pool,
  type PoolConnection,
  type PoolOptions,
  type RowDataPacket,
  type ResultSetHeader,
} from "mysql2/promise";

export interface QueryResult<T = Record<string, unknown>> {
  rows: T[];
  rowCount: number;
  insertId?: number;
}

const globalForDb = globalThis as unknown as {
  mysqlPool?: Pool;
  dbUnreachableUntil?: number;
};

export function isDbConfigured(): boolean {
  const dsUrl = process.env.DATASOURCE_URL;
  const dbUrl = process.env.DATABASE_URL;
  return Boolean((dsUrl && dsUrl.trim().length > 0) || (dbUrl && dbUrl.trim().length > 0));
}

export interface ParsedMysqlConfig {
  host: string;
  port: number;
  user: string;
  password: string;
  database: string;
  createDatabaseIfNotExist: boolean;
  ssl?: { rejectUnauthorized: boolean };
}

/**
 * Parses DATASOURCE_URL (supports jdbc:mysql://... and mysql://...)
 * combined with DATASOURCE_USERNAME / DATASOURCE_PASSWORD,
 * or falls back to DATABASE_URL.
 */
export function parseMysqlDatasourceConfig(): ParsedMysqlConfig | null {
  const rawUrl = (process.env.DATASOURCE_URL || process.env.DATABASE_URL || "").trim();
  if (!rawUrl) return null;

  const normalizedUrl = rawUrl.replace(/^jdbc:/i, "");

  let host = "localhost";
  let port = 3306;
  let database = "mycine";
  let urlUser = "";
  let urlPassword = "";
  let createDatabaseIfNotExist = false;
  let useSsl: boolean | undefined;

  try {
    const parsed = new URL(normalizedUrl);
    host = parsed.hostname || "localhost";
    port = parsed.port ? Number(parsed.port) : 3306;
    const pathDb = parsed.pathname.replace(/^\/+/, "");
    if (pathDb) database = pathDb;
    if (parsed.username) urlUser = decodeURIComponent(parsed.username);
    if (parsed.password) urlPassword = decodeURIComponent(parsed.password);

    const createDbParam = parsed.searchParams.get("createDatabaseIfNotExist");
    if (createDbParam === "true") createDatabaseIfNotExist = true;

    const useSslParam = parsed.searchParams.get("useSSL") ?? parsed.searchParams.get("sslmode");
    if (useSslParam === "false" || useSslParam === "disable") {
      useSsl = false;
    } else if (useSslParam === "true" || useSslParam === "require") {
      useSsl = true;
    }
  } catch {
    // Fallback to defaults if URL is malformed
  }

  const user =
    process.env.DATASOURCE_USERNAME !== undefined && process.env.DATASOURCE_USERNAME !== ""
      ? process.env.DATASOURCE_USERNAME
      : urlUser || "root";

  const password =
    process.env.DATASOURCE_PASSWORD !== undefined
      ? process.env.DATASOURCE_PASSWORD
      : urlPassword;

  const isLocal = host === "localhost" || host === "127.0.0.1";
  const enableSsl = useSsl !== undefined ? useSsl : !isLocal;

  return {
    host,
    port,
    user,
    password,
    database,
    createDatabaseIfNotExist,
    ssl: enableSsl ? { rejectUnauthorized: false } : undefined,
  };
}

export function getPool(): Pool | null {
  if (!isDbConfigured()) {
    return null;
  }

  if (!globalForDb.mysqlPool) {
    const cfg = parseMysqlDatasourceConfig();
    if (!cfg) return null;

    const options: PoolOptions = {
      host: cfg.host,
      port: cfg.port,
      user: cfg.user,
      password: cfg.password,
      database: cfg.database,
      waitForConnections: true,
      connectionLimit: process.env.NODE_ENV === "production" ? 5 : 10,
      connectTimeout: 2_500,
      ssl: cfg.ssl,
      charset: "utf8mb4",
    };

    globalForDb.mysqlPool = mysql.createPool(options);
  }

  return globalForDb.mysqlPool;
}

function sanitizeParams(params: unknown[]): unknown[] {
  return params.map((p) => (p === undefined ? null : p));
}

/**
 * Execute a parameterized query safely against MySQL.
 * If the database is not configured, returns null without throwing an unhandled exception.
 */
export async function query<T = Record<string, unknown>>(
  sql: string,
  params: unknown[] = []
): Promise<QueryResult<T> | null> {
  if (
    globalForDb.dbUnreachableUntil &&
    Date.now() < globalForDb.dbUnreachableUntil
  ) {
    return null;
  }

  const pool = getPool();
  if (!pool) {
    return null;
  }

  try {
    const [result] = await pool.query<RowDataPacket[] | ResultSetHeader>(
      sql,
      sanitizeParams(params)
    );
    globalForDb.dbUnreachableUntil = undefined;

    if (Array.isArray(result)) {
      return {
        rows: result as unknown as T[],
        rowCount: result.length,
      };
    }

    return {
      rows: [],
      rowCount: result.affectedRows ?? 0,
      insertId: result.insertId,
    };
  } catch (error) {
    const code = (error as { code?: string } | null)?.code;
    if (code === "ECONNREFUSED" || code === "ETIMEDOUT" || code === "ENOTFOUND") {
      globalForDb.dbUnreachableUntil = Date.now() + 10_000;
    }
    console.error("[db:query error]", {
      message: error instanceof Error ? error.message || code || "DB error" : String(error),
      sql,
    });
    throw error;
  }
}

/**
 * Run operations within a single MySQL database transaction.
 */
export async function withTransaction<T>(
  callback: (conn: PoolConnection) => Promise<T>
): Promise<T | null> {
  const pool = getPool();
  if (!pool) {
    return null;
  }

  const conn = await pool.getConnection();
  try {
    await conn.beginTransaction();
    const result = await callback(conn);
    await conn.commit();
    return result;
  } catch (err) {
    await conn.rollback();
    console.error("[db:transaction error]", err);
    throw err;
  } finally {
    conn.release();
  }
}
