import { NextRequest, NextResponse } from "next/server";
import { userRepository } from "@/lib/repositories/userRepository";
import { mapUserRowToProfile } from "@/lib/db/types";
import {
  hashPassword,
  signSessionToken,
  setSessionCookie,
} from "@/lib/auth/session";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const email = String(body?.email || "").trim().toLowerCase();
    const password = String(body?.password || "");
    const rawUsername = String(body?.username || "").trim();

    if (!email || !email.includes("@")) {
      return NextResponse.json(
        { status: "error", message: "Email không hợp lệ." },
        { status: 400 }
      );
    }

    if (password.length < 6) {
      return NextResponse.json(
        { status: "error", message: "Mật khẩu phải có ít nhất 6 ký tự." },
        { status: 400 }
      );
    }

    const existing = await userRepository.findUserByEmail(email);
    if (existing) {
      return NextResponse.json(
        { status: "error", message: "Email này đã được đăng ký." },
        { status: 409 }
      );
    }

    let username = rawUsername || email.split("@")[0];
    const existingUsername = await userRepository.findUserByUsername(username);
    if (existingUsername) {
      username = `${username}_${Math.floor(1000 + Math.random() * 9000)}`;
    }

    const role = "user";
    const created = await userRepository.createUser({
      email,
      username,
      passwordHash: hashPassword(password),
      role,
    });

    if (!created) {
      return NextResponse.json(
        { status: "error", message: "Không thể tạo tài khoản." },
        { status: 500 }
      );
    }

    const token = signSessionToken({
      uid: created.id,
      email: created.email,
      role: created.role,
    });
    await setSessionCookie(token);

    return NextResponse.json({
      status: "success",
      user: mapUserRowToProfile(created),
    });
  } catch (err) {
    console.error("[POST /api/auth/register] Error:", err);
    return NextResponse.json(
      { status: "error", message: "Đăng ký thất bại. Vui lòng thử lại." },
      { status: 500 }
    );
  }
}
