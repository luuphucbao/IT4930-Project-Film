// ==============================================================================
// app/api/user/sync/route.ts
// User Identity Synchronization with MySQL
// ==============================================================================

import { NextRequest, NextResponse } from "next/server";
import { isDbConfigured } from "@/lib/db/client";
import { userRepository } from "@/lib/repositories/userRepository";
import { mapUserRowToProfile } from "@/lib/db/types";
import { getAuthenticatedUser } from "@/lib/auth/session";

export async function POST(request: NextRequest) {
  const authUser = await getAuthenticatedUser(request);
  if (!authUser) {
    return NextResponse.json(
      { status: "error", message: "Unauthorized: Authentication required" },
      { status: 401 }
    );
  }

  const userId = authUser.id;
  const email = authUser.email;
  const username = authUser.username || email.split("@")[0] || "User";

  if (!isDbConfigured()) {
    return NextResponse.json({
      status: "success",
      user: {
        id: userId,
        email,
        username,
        avatarUrl: authUser.avatar_url ?? undefined,
        createdAt: authUser.created_at,
      },
      fallback: true,
    });
  }

  try {
    let userRow = await userRepository.findUserById(userId);

    if (!userRow) {
      userRow = await userRepository.ensureUser({
        id: userId,
        email,
        username,
        avatarUrl: authUser.avatar_url ?? undefined,
      });
    }

    if (!userRow) {
      return NextResponse.json(
        { status: "error", message: "Failed to synchronize user profile" },
        { status: 500 }
      );
    }

    return NextResponse.json({
      status: "success",
      user: mapUserRowToProfile(userRow),
      fallback: false,
    });
  } catch (error) {
    console.error("[User Sync POST error]", error);
    return NextResponse.json(
      { status: "error", message: "Internal server error during user sync" },
      { status: 500 }
    );
  }
}
