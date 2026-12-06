import {
  query,
  withTransaction,
  getPool,
  isDbConfigured,
  parseMysqlDatasourceConfig,
  type QueryResult,
} from "./client";

export {
  query,
  withTransaction,
  getPool,
  isDbConfigured,
  parseMysqlDatasourceConfig,
  type QueryResult,
};

export async function queryDb<T = Record<string, unknown>>(
  sql: string,
  params: unknown[] = []
): Promise<{ rows: T[]; rowCount: number; insertId?: number }> {
  const res = await query<T>(sql, params);
  return {
    rows: res?.rows ?? [],
    rowCount: res?.rowCount ?? 0,
    insertId: res?.insertId,
  };
}

// Backward-compatible alias
export const queryPg = queryDb;
