import { NextRequest, NextResponse } from "next/server";
import { fetchPythonBackend } from "@/lib/intelligenceBackend";
import type { CinemaDnaResponse } from "@/types/intelligence";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { ok, data } = await fetchPythonBackend<CinemaDnaResponse>(
      "/api/v1/user/cinema-dna",
      { method: "POST", body, timeoutMs: 4500 }
    );

    if (!ok || !data) {
      return NextResponse.json({
        matched_count: 0,
        total_submitted: Array.isArray(body?.items) ? body.items.length : 0,
        aspects: [],
        top_tags: [],
        favorite_genres: [],
        summary: "Máy chủ dữ liệu đang ngoại tuyến hoặc chưa khởi động.",
      } satisfies CinemaDnaResponse);
    }

    return NextResponse.json(data);
  } catch {
    return NextResponse.json({
      matched_count: 0,
      total_submitted: 0,
      aspects: [],
      top_tags: [],
      favorite_genres: [],
      summary: "Không thể tổng hợp hồ sơ gu phim lúc này.",
    } satisfies CinemaDnaResponse);
  }
}
