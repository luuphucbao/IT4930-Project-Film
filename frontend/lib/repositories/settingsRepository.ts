// ==============================================================================
// lib/repositories/settingsRepository.ts
// User Settings Database Repository Layer
// ==============================================================================

import { query } from "@/lib/db/client";
import { type UserSettingsRow, mapSettingsRowToAppSettings } from "@/lib/db/types";
import { userRepository } from "@/lib/repositories/userRepository";
import type { AppSettings } from "@/types/movie";

const DEFAULT_SETTINGS: AppSettings = {
  theme: "system",
  autoPlay: true,
  soundEnabled: true,
  preferredQuality: "auto",
  playbackSpeed: 1,
  preferredSource: "auto",
  autoSwitchSource: false,
};

export const settingsRepository = {
  async getSettingsByUserId(userId: string): Promise<AppSettings> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return DEFAULT_SETTINGS;

    const res = await query<UserSettingsRow>(
      "SELECT * FROM user_settings WHERE user_id = ? LIMIT 1",
      [realUserId]
    );

    if (!res || res.rows.length === 0) {
      return DEFAULT_SETTINGS;
    }

    return mapSettingsRowToAppSettings(res.rows[0]);
  },

  async upsertSettings(
    userId: string,
    partial: Partial<AppSettings>
  ): Promise<AppSettings> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return { ...DEFAULT_SETTINGS, ...partial };

    const current = await this.getSettingsByUserId(realUserId);
    const merged = { ...current, ...partial };

    const cleanTheme =
      merged.theme === "dark" || merged.theme === "light"
        ? merged.theme
        : "system";
    const cleanQuality =
      merged.preferredQuality === "HD" || merged.preferredQuality === "FHD"
        ? merged.preferredQuality
        : "auto";
    const cleanSpeed =
      typeof merged.playbackSpeed === "number" && merged.playbackSpeed > 0
        ? merged.playbackSpeed
        : 1;
    const cleanSource =
      merged.preferredSource &&
      ["auto", "k20", "vsmov", "phimhdcss", "chophim", "kkphim", "nguonc"].includes(merged.preferredSource)
        ? merged.preferredSource
        : "auto";

    try {
      await query(
        `INSERT INTO user_settings (user_id, theme, autoplay, sound_enabled, preferred_quality, playback_speed, preferred_source, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP(3))
         ON DUPLICATE KEY UPDATE
           theme = VALUES(theme),
           autoplay = VALUES(autoplay),
           sound_enabled = VALUES(sound_enabled),
           preferred_quality = VALUES(preferred_quality),
           playback_speed = VALUES(playback_speed),
           preferred_source = VALUES(preferred_source),
           updated_at = CURRENT_TIMESTAMP(3)`,
        [
          realUserId,
          cleanTheme,
          Boolean(merged.autoPlay),
          Boolean(merged.soundEnabled),
          cleanQuality,
          cleanSpeed,
          cleanSource,
        ]
      );

      const res = await query<UserSettingsRow>(
        "SELECT * FROM user_settings WHERE user_id = ? LIMIT 1",
        [realUserId]
      );
      if (res && res.rows.length > 0) {
        return mapSettingsRowToAppSettings(res.rows[0]);
      }
    } catch (err) {
      console.warn(
        "[SettingsRepository] Upsert with playback_speed/preferred_source failed, trying legacy query",
        err
      );
      await query(
        `INSERT INTO user_settings (user_id, theme, autoplay, sound_enabled, preferred_quality, updated_at)
         VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP(3))
         ON DUPLICATE KEY UPDATE
           theme = VALUES(theme),
           autoplay = VALUES(autoplay),
           sound_enabled = VALUES(sound_enabled),
           preferred_quality = VALUES(preferred_quality),
           updated_at = CURRENT_TIMESTAMP(3)`,
        [
          realUserId,
          cleanTheme,
          Boolean(merged.autoPlay),
          Boolean(merged.soundEnabled),
          cleanQuality,
        ]
      );

      const res = await query<UserSettingsRow>(
        "SELECT * FROM user_settings WHERE user_id = ? LIMIT 1",
        [realUserId]
      );
      if (res && res.rows.length > 0) {
        return {
          ...mapSettingsRowToAppSettings(res.rows[0]),
          playbackSpeed: cleanSpeed,
          preferredSource: cleanSource,
        };
      }
    }

    return merged;
  },
};
