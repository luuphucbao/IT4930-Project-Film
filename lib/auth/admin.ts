import { NextRequest, NextResponse } from "next/server";
import { getAuthenticatedUser, type AuthUser } from "@/lib/auth/session";

export function isAdminRole(role?: string | null): boolean {
  return (role || "").trim().toLowerCase() === "admin";
}

/**
 * Verifies that the request is from an authenticated user with role "admin".
 * Supports both Cookie-based Web sessions and Bearer-token Android mobile requests.
 */
export async function requireAdminUser(
  request: NextRequest
): Promise<{ user: AuthUser; errorResponse?: undefined } | { user?: undefined; errorResponse: NextResponse }> {
  const authUser = await getAuthenticatedUser(request);

  if (!authUser) {
    return {
      errorResponse: NextResponse.json(
        {
          status: false,
          message: "Unauthorized: Yêu cầu đăng nhập tài khoản quản trị.",
        },
        { status: 401 }
      ),
    };
  }

  if (!isAdminRole(authUser.role)) {
    return {
      errorResponse: NextResponse.json(
        {
          status: false,
          message: "Forbidden: Quyền truy cập chỉ dành riêng cho Quản trị viên hệ thống (role: admin).",
        },
        { status: 403 }
      ),
    };
  }

  return { user: authUser };
}
