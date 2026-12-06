import { NextRequest, NextResponse } from "next/server";
import { userRepository } from "@/lib/repositories/userRepository";
import { mapUserRowToProfile } from "@/lib/db/types";
import {
  verifyPassword,
  signSessionToken,
  setSessionCookie,
} from "@/lib/auth/session";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const email = String(body?.email || "").trim().toLowerCase();
    const password = String(body?.password || "");

    if (!email || !password) {
      return NextResponse.json(
        { status: "error", message: "Vui lòng nhập email và mật khẩu." },
        { status: 400 }
      );
    }

    const user = await userRepository.findUserByEmail(email);
    if (!user || !verifyPassword(password, user.password_hash)) {
      return NextResponse.json(
        { status: "error", message: "Email hoặc mật khẩu không chính xác." },
        { status: 401 }
      );
    }

    if ((user.status || "active").toLowerCase() === "suspended") {
      return NextResponse.json(
        {
          status: "error",
          message: "Tài khoản của bạn đã bị tạm khóa.",
        },
        { status: 403 }
      );
    }

    const token = signSessionToken({
      uid: user.id,
      email: user.email,
      role: user.role,
    });
    await setSessionCookie(token);

    return NextResponse.json({
      status: "success",
      user: mapUserRowToProfile(user),
    });
  } catch (err) {
    console.error("[POST /api/auth/login] Error:", err);
    return NextResponse.json(
      { status: "error", message: "Đăng nhập thất bại. Vui lòng thử lại." },
      { status: 500 }
    );
  }
}
