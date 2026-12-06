// ==============================================================================
// app/api/user/profile/route.ts
// User Profile API (Get & Update Username, Avatar)
// ==============================================================================

import { NextRequest, NextResponse } from "next/server";
import { isDbConfigured } from "@/lib/db/client";
import { userRepository } from "@/lib/repositories/userRepository";
import { mapUserRowToProfile } from "@/lib/db/types";
import { getAuthenticatedUser } from "@/lib/auth/session";

export async function GET(request: NextRequest) {
  const authUser = await getAuthenticatedUser(request);
  if (!authUser) {
    return NextResponse.json(
      { status: "error", message: "Unauthorized: Authentication required" },
      { status: 401 }
    );
  }

  const userId = authUser.id;
  let profile = null;

  if (isDbConfigured()) {
    try {
      const row = await userRepository.findUserById(userId);
      if (row) {
        profile = mapUserRowToProfile(row);
      }
    } catch (err) {
      console.warn("[Profile GET DB error]", err);
    }
  }

  if (!profile) {
    profile = {
      id: userId,
      email: authUser.email,
      username: authUser.username,
      avatarUrl: authUser.avatar_url ?? undefined,
      role: authUser.role || "user",
      createdAt: authUser.created_at,
    };
  }

  return NextResponse.json({
    status: "success",
    user: profile,
  });
}

export async function PATCH(request: NextRequest) {
  const authUser = await getAuthenticatedUser(request);
  if (!authUser) {
    return NextResponse.json(
      { status: "error", message: "Unauthorized: Authentication required" },
      { status: 401 }
    );
  }

  const userId = authUser.id;

  try {
    const body = await request.json();
    const { username, avatarUrl } = body;

    if (!username && avatarUrl === undefined) {
      return NextResponse.json(
        { status: "error", message: "No profile update fields provided" },
        { status: 400 }
      );
    }

    if (isDbConfigured()) {
      const updatedRow = await userRepository.updateProfile(userId, {
        username: username?.trim(),
        avatarUrl,
      });

      if (updatedRow) {
        return NextResponse.json({
          status: "success",
          user: mapUserRowToProfile(updatedRow),
          message: "Cập nhật hồ sơ thành công",
        });
      }
    }

    return NextResponse.json({
      status: "success",
      user: {
        id: userId,
        email: authUser.email,
        username: username?.trim() || authUser.username,
        avatarUrl: avatarUrl !== undefined ? avatarUrl : authUser.avatar_url ?? undefined,
        createdAt: authUser.created_at,
      },
      message: "Cập nhật hồ sơ thành công",
    });
  } catch (error: unknown) {
    console.error("[Profile PATCH error]", error);
    const err = error as { code?: string; message?: string };
    if (err.code === "ER_DUP_ENTRY" || err.message?.includes("Duplicate entry")) {
      return NextResponse.json(
        { status: "error", message: "Tên người dùng đã tồn tại. Vui lòng chọn tên khác." },
        { status: 409 }
      );
    }

    return NextResponse.json(
      { status: "error", message: "Failed to update user profile" },
      { status: 500 }
    );
  }
}
