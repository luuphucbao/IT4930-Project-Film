"use client";

import { useEffect, useRef, useState, useCallback, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import Hls, { type HlsConfig } from "hls.js";
import {
  Play,
  Pause,
  Volume2,
  Volume1,
  VolumeX,
  Maximize,
  Minimize,
  RotateCcw,
  RotateCw,
  Settings,
  Loader2,
  AlertCircle,
  Sun,
  Lock,
  Unlock,
  SkipBack,
  SkipForward,
  PictureInPicture,
  Info,
  Languages,
  Captions,
  X,
  Check,
} from "lucide-react";
import { exitFullscreenSafely, type AudioServerInfo } from "@/contexts/GlobalPlayerContext";
import { episodeProgressStore } from "@/services/userStore";
import { stripAdsFromM3u8, stripPngPrefixFromTs } from "@/lib/hlsCleaner";
import type { SubtitleTrack } from "@/services/videoSources/types";

const DefaultHlsLoader = Hls.DefaultConfig.loader;

class AdStripPlaylistLoader extends DefaultHlsLoader {
  load(
    context: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[0],
    config: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[1],
    callbacks: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[2]
  ) {
    const origOnSuccess = callbacks.onSuccess;
    const wrappedCallbacks = {
      ...callbacks,
      onSuccess: (
        response: Parameters<typeof origOnSuccess>[0],
        stats: Parameters<typeof origOnSuccess>[1],
        ctx: Parameters<typeof origOnSuccess>[2],
        networkDetails: Parameters<typeof origOnSuccess>[3]
      ) => {
        if (typeof response.data === "string" && response.data.includes("#EXTINF:")) {
          try {
            const mediaUrl = response.url || ctx.url || "";
            const res = stripAdsFromM3u8(response.data, mediaUrl);
            if (res.removedSegments > 0) {
              response.data = res.cleaned;
            }
          } catch {
            // Preserve original manifest on any parse edge case
          }
        }
        origOnSuccess(response, stats, ctx, networkDetails);
      },
    };
    super.load(context, config, wrappedCallbacks);
  }
}

class PngUnwrapFragmentLoader extends DefaultHlsLoader {
  load(
    context: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[0],
    config: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[1],
    callbacks: Parameters<InstanceType<typeof DefaultHlsLoader>["load"]>[2]
  ) {
    const origOnSuccess = callbacks.onSuccess;
    const wrappedCallbacks = {
      ...callbacks,
      onSuccess: (
        response: Parameters<typeof origOnSuccess>[0],
        stats: Parameters<typeof origOnSuccess>[1],
        ctx: Parameters<typeof origOnSuccess>[2],
        networkDetails: Parameters<typeof origOnSuccess>[3]
      ) => {
        if (response.data instanceof ArrayBuffer) {
          const stripped = stripPngPrefixFromTs(new Uint8Array(response.data));
          if (stripped.buffer !== response.data) {
            response.data =
              stripped.byteOffset === 0 && stripped.byteLength === stripped.buffer.byteLength
                ? (stripped.buffer as ArrayBuffer)
                : (stripped.buffer.slice(
                    stripped.byteOffset,
                    stripped.byteOffset + stripped.byteLength
                  ) as ArrayBuffer);
          } else if (stripped.byteOffset !== 0 || stripped.byteLength !== response.data.byteLength) {
            response.data = response.data.slice(
              stripped.byteOffset,
              stripped.byteOffset + stripped.byteLength
            );
          }
        }
        origOnSuccess(response, stats, ctx, networkDetails);
      },
    };
    super.load(context, config, wrappedCallbacks);
  }
}

export function getFullscreenElement(): Element | null {
  if (typeof document === "undefined") return null;
  return (
    document.fullscreenElement ||
    (document as unknown as { webkitFullscreenElement?: Element }).webkitFullscreenElement ||
    (document as unknown as { mozFullScreenElement?: Element }).mozFullScreenElement ||
    (document as unknown as { msFullscreenElement?: Element }).msFullscreenElement ||
    null
  );
}

interface CustomHlsPlayerProps {
  src: string;
  poster?: string;
  subtitles?: SubtitleTrack[];
  stripPng?: boolean;
  stripAds?: boolean;
  initialTime?: number;
  autoPlay?: boolean;
  initialPlaybackRate?: number;
  skipSeconds?: number;
  preferredQuality?: string;
  autoPlayNext?: boolean;
  onAutoPlayNextChange?: (enabled: boolean) => void;
  hasPrevEpisode?: boolean;
  hasNextEpisode?: boolean;
  onPrevEpisode?: () => void;
  onNextEpisode?: () => void;
  onTimeUpdate?: (currentTime: number, duration: number) => void;
  onEnded?: () => void;
  onError?: (error: string) => void;
  onPlayingChange?: (playing: boolean) => void;
  onVideoRef?: (el: HTMLVideoElement | null) => void;
  isMini?: boolean;
  sourceSwitchWarning?: boolean;
  onDismissSourceWarning?: () => void;
  isEpisodeTransitioning?: boolean;
  availableServers?: AudioServerInfo[];
  activeServerIndex?: number;
  onSwitchServer?: (index: number) => void;
  movieSlug?: string;
  episodeSlug?: string;
  season?: number;
  onMinimize?: () => void;
  onExpand?: () => void;
  onFinishEpisodeTransition?: (success: boolean) => void;
}

interface QualityLevel {
  height: number;
  bitrate: number;
  label: string;
  index: number;
}

function formatTime(seconds: number): string {
  if (isNaN(seconds) || seconds < 0) return "00:00";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  if (h > 0) {
    return `${h}:${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  }
  return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
}

/**
 * Resolves best quality index based on preferred quality setting.
 * Prioritizes exact 1080p if available, fallbacks to Auto (-1) if not found.
 */
function selectQualityLevel(
  levels: QualityLevel[],
  prefQuality?: string
): number {
  if (!levels || levels.length === 0 || !prefQuality || prefQuality === "auto") {
    return -1; // Auto adaptive
  }

  const normalized = prefQuality.toLowerCase();

  // If user preferred FHD / 1080p
  if (normalized === "fhd" || normalized.includes("1080")) {
    const exact1080 = levels.find((l) => l.height === 1080);
    if (exact1080) return exact1080.index;
    const highLevel = levels.find((l) => l.height >= 1080);
    if (highLevel) return highLevel.index;
    return -1; // Fallback to Auto
  }

  // If user preferred HD / 720p
  if (normalized === "hd" || normalized.includes("720")) {
    const exact720 = levels.find((l) => l.height === 720);
    if (exact720) return exact720.index;
    const highLevel = levels.find((l) => l.height >= 720);
    if (highLevel) return highLevel.index;
    return -1; // Fallback to Auto
  }

  return -1;
}

export default function CustomHlsPlayer({
  src,
  poster,
  subtitles = [],
  stripPng = false,
  stripAds = true,
  initialTime = 0,
  autoPlay = true,
  initialPlaybackRate = 1,
  skipSeconds = 10,
  preferredQuality = "auto",
  autoPlayNext = true,
  onAutoPlayNextChange,
  hasPrevEpisode = false,
  hasNextEpisode = false,
  onPrevEpisode,
  onNextEpisode,
  onTimeUpdate,
  onEnded,
  onError,
  onPlayingChange,
  onVideoRef,
  isMini = false,
  sourceSwitchWarning = false,
  onDismissSourceWarning,
  isEpisodeTransitioning = false,
  availableServers = [],
  activeServerIndex = 0,
  onSwitchServer,
  movieSlug,
  episodeSlug,
  season,
  onMinimize,
  onExpand,
  onFinishEpisodeTransition,
}: CustomHlsPlayerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const hlsRef = useRef<Hls | null>(null);
  const hideControlsTimer = useRef<NodeJS.Timeout | null>(null);
  const loadSessionIdRef = useRef<number>(0);
  const prevEpisodeSlugRef = useRef<string | undefined>(episodeSlug);
  const prevSrcRef = useRef<string>(src);
  const isEpisodeSwitchRef = useRef<boolean>(false);

  const isMiniRef = useRef(isMini);
  const onExpandRef = useRef(onExpand);
  const onMinimizeRef = useRef(onMinimize);
  const onPlayingChangeRef = useRef(onPlayingChange);

  useEffect(() => {
    isMiniRef.current = isMini;
    onExpandRef.current = onExpand;
    onMinimizeRef.current = onMinimize;
    onPlayingChangeRef.current = onPlayingChange;
  }, [isMini, onExpand, onMinimize, onPlayingChange]);

  useEffect(() => {
    if (videoRef.current) {
      onVideoRef?.(videoRef.current);
    }
    return () => {
      onVideoRef?.(null);
      onPlayingChangeRef.current?.(false);
    };
  }, [onVideoRef]);

  const skipSec = typeof skipSeconds === "number" && skipSeconds > 0 ? skipSeconds : 10;

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [buffered, setBuffered] = useState(0);
  const [volume, setVolume] = useState(() => {
    if (typeof window !== "undefined") {
      try {
        const v = localStorage.getItem("mycine_player_volume");
        if (v !== null) {
          const parsed = parseFloat(v);
          if (!isNaN(parsed) && parsed >= 0 && parsed <= 1) return parsed;
        }
      } catch {}
    }
    return 1;
  });

  const [isMuted, setIsMuted] = useState(() => {
    if (typeof window !== "undefined") {
      try {
        const m = localStorage.getItem("mycine_player_muted");
        if (m !== null) return m === "true";
      } catch {}
    }
    return false;
  });

  const volumeRef = useRef(volume);
  const isMutedRef = useRef(isMuted);

  useEffect(() => {
    volumeRef.current = volume;
    try {
      if (typeof window !== "undefined") {
        localStorage.setItem("mycine_player_volume", String(volume));
      }
    } catch {}
  }, [volume]);

  useEffect(() => {
    isMutedRef.current = isMuted;
    try {
      if (typeof window !== "undefined") {
        localStorage.setItem("mycine_player_muted", String(isMuted));
      }
    } catch {}
  }, [isMuted]);

  const syncMediaAudio = useCallback((video: HTMLVideoElement) => {
    video.volume = volumeRef.current;
    video.muted = isMutedRef.current;
  }, []);
  const [playbackRate, setPlaybackRate] = useState(initialPlaybackRate || 1);
  const [prevInitialPlaybackRate, setPrevInitialPlaybackRate] = useState(initialPlaybackRate);
  if (initialPlaybackRate !== prevInitialPlaybackRate) {
    setPrevInitialPlaybackRate(initialPlaybackRate);
    setPlaybackRate(initialPlaybackRate || 1);
  }
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isBuffering, setIsBuffering] = useState(true);
  const [showControls, setShowControls] = useState(true);
  const [showSettings, setShowSettings] = useState(false);
  const settingsBtnRef = useRef<HTMLButtonElement>(null);
  const settingsMenuRef = useRef<HTMLDivElement>(null);

  // Audio track menu state in fullscreen
  const [showAudioMenu, setShowAudioMenu] = useState(false);
  const audioBtnRef = useRef<HTMLButtonElement>(null);
  const audioMenuRef = useRef<HTMLDivElement>(null);

  const [settingsCoords, setSettingsCoords] = useState<{ bottom: number; right: number }>({
    bottom: 60,
    right: 16,
  });

  const updateSettingsCoords = useCallback(() => {
    if (typeof window === "undefined" || !settingsBtnRef.current) return;
    const rect = settingsBtnRef.current.getBoundingClientRect();
    const bottom = Math.max(8, window.innerHeight - rect.top + 8);
    const right = Math.max(8, window.innerWidth - rect.right);
    setSettingsCoords({ bottom, right });
  }, []);

  // Sync coords and handle outside clicks for dropdown menus
  useEffect(() => {
    if (!showSettings && !showAudioMenu) return;
    if (showSettings) updateSettingsCoords();

    const onScrollOrResize = () => {
      if (showSettings) updateSettingsCoords();
    };

    const handleClickOutside = (e: MouseEvent | TouchEvent) => {
      const target = e.target as HTMLElement;
      if (
        settingsBtnRef.current?.contains(target) ||
        settingsMenuRef.current?.contains(target) ||
        audioBtnRef.current?.contains(target) ||
        audioMenuRef.current?.contains(target)
      ) {
        return;
      }
      setShowSettings(false);
      setShowAudioMenu(false);
    };

    window.addEventListener("scroll", onScrollOrResize, { passive: true });
    window.addEventListener("resize", onScrollOrResize, { passive: true });
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("touchstart", handleClickOutside, { passive: true });

    return () => {
      window.removeEventListener("scroll", onScrollOrResize);
      window.removeEventListener("resize", onScrollOrResize);
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("touchstart", handleClickOutside);
    };
  }, [showSettings, showAudioMenu, updateSettingsCoords]);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Player Lock state
  const [isLocked, setIsLocked] = useState(false);
  const [showLockHint, setShowLockHint] = useState(false);
  const lockHintTimerRef = useRef<NodeJS.Timeout | null>(null);

  const showLockHintToast = useCallback(() => {
    setShowLockHint(true);
    if (lockHintTimerRef.current) clearTimeout(lockHintTimerRef.current);
    lockHintTimerRef.current = setTimeout(() => {
      setShowLockHint(false);
    }, 1500);
  }, []);

  // Picture-in-Picture state
  const [isPip, setIsPip] = useState(false);
  const supportsPip = useSyncExternalStore(
    () => () => {},
    () =>
      typeof document !== "undefined" &&
      "pictureInPictureEnabled" in document &&
      Boolean(document.pictureInPictureEnabled),
    () => false
  );

  // Double-tap visual feedback state ({ side: 'left' | 'right', seconds: number })
  const [doubleTapFeedback, setDoubleTapFeedback] = useState<{
    side: "left" | "right";
    seconds: number;
  } | null>(null);
  const doubleTapFeedbackTimer = useRef<NodeJS.Timeout | null>(null);

  // Quality levels
  const [qualityLevels, setQualityLevels] = useState<QualityLevel[]>([]);
  const [currentQuality, setCurrentQuality] = useState<number>(-1); // -1 = Auto

  // Subtitle track selection (-1 = Off)
  const subtitlesKey = subtitles.map((s) => `${s.lang}:${s.url}`).join("|");
  const [activeSubtitleIndex, setActiveSubtitleIndex] = useState<number>(() => {
    if (subtitles.length === 0) return -1;
    const viIdx = subtitles.findIndex((s) => s.lang === "vi");
    return viIdx >= 0 ? viIdx : 0;
  });
  const [prevSubtitlesKey, setPrevSubtitlesKey] = useState<string>(subtitlesKey);
  if (subtitlesKey !== prevSubtitlesKey) {
    setPrevSubtitlesKey(subtitlesKey);
    if (subtitles.length === 0) {
      setActiveSubtitleIndex(-1);
    } else {
      const viIdx = subtitles.findIndex((s) => s.lang === "vi");
      setActiveSubtitleIndex(viIdx >= 0 ? viIdx : 0);
    }
  }

  // Sync active subtitle track onto native HTMLVideoElement textTracks
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    const applyTracks = () => {
      const tracks = video.textTracks;
      for (let i = 0; i < tracks.length; i++) {
        tracks[i].mode = i === activeSubtitleIndex ? "showing" : "hidden";
      }
    };
    applyTracks();
    video.addEventListener("loadedmetadata", applyTracks);
    return () => {
      video.removeEventListener("loadedmetadata", applyTracks);
    };
  }, [activeSubtitleIndex, subtitlesKey, src]);

  // Brightness simulation overlay (0.2 to 1.0)
  const [brightness, setBrightness] = useState<number>(1);
  const [gestureHud, setGestureHud] = useState<{
    type: "volume" | "brightness";
    value: number;
  } | null>(null);
  const gestureHudTimer = useRef<NodeJS.Timeout | null>(null);

  // Horizontal seek gesture HUD state
  const [seekHud, setSeekHud] = useState<{
    targetTime: number;
    delta: number;
  } | null>(null);

  // Swipe-to-dismiss for source switch warning
  const warningTouchStartY = useRef<number | null>(null);
  const handleWarningTouchStart = (e: React.TouchEvent) => {
    warningTouchStartY.current = e.touches[0]?.clientY ?? null;
  };
  const handleWarningTouchEnd = (e: React.TouchEvent) => {
    if (warningTouchStartY.current !== null) {
      const endY = e.changedTouches[0]?.clientY ?? warningTouchStartY.current;
      if (warningTouchStartY.current - endY > 15) {
        onDismissSourceWarning?.();
      }
    }
    warningTouchStartY.current = null;
  };

  const showGestureHud = useCallback((type: "volume" | "brightness", val: number) => {
    if (!isFullscreen) return;
    setGestureHud({ type, value: val });
    if (gestureHudTimer.current) clearTimeout(gestureHudTimer.current);
    gestureHudTimer.current = setTimeout(() => {
      setGestureHud(null);
    }, 1200);
  }, [isFullscreen]);

  const showDoubleTapFeedback = useCallback((side: "left" | "right", seconds: number) => {
    setDoubleTapFeedback({ side, seconds });
    if (doubleTapFeedbackTimer.current) clearTimeout(doubleTapFeedbackTimer.current);
    doubleTapFeedbackTimer.current = setTimeout(() => {
      setDoubleTapFeedback(null);
    }, 850);
  }, []);

  // Update video element playback rate when initialPlaybackRate changes
  useEffect(() => {
    if (videoRef.current && initialPlaybackRate) {
      videoRef.current.playbackRate = initialPlaybackRate;
    }
  }, [initialPlaybackRate]);

  // Reset controls timer on user activity
  const triggerControls = useCallback(() => {
    if (isMini || isLocked) return;
    setShowControls(true);
    if (hideControlsTimer.current) clearTimeout(hideControlsTimer.current);
    hideControlsTimer.current = setTimeout(() => {
      setShowControls(false);
      setShowSettings(false);
      setShowAudioMenu(false);
    }, 3000);
  }, [isMini, isLocked]);

  const onErrorRef = useRef(onError);
  useEffect(() => {
    onErrorRef.current = onError;
  }, [onError]);

  const initialTimeRef = useRef(initialTime);
  useEffect(() => {
    initialTimeRef.current = initialTime;
  }, [initialTime]);
  const initialTimeAppliedRef = useRef(false);

  const playbackRateRef = useRef(playbackRate);
  useEffect(() => {
    playbackRateRef.current = playbackRate;
    if (videoRef.current) {
      videoRef.current.playbackRate = playbackRate;
    }
  }, [playbackRate]);

  const preferredQualityRef = useRef(preferredQuality);
  useEffect(() => {
    preferredQualityRef.current = preferredQuality;
    // Dynamic quality change: if HLS is active, switch level seamlessly without recreate
    if (hlsRef.current && qualityLevels.length > 0) {
      const targetQualityIdx = selectQualityLevel(qualityLevels, preferredQuality);
      hlsRef.current.currentLevel = targetQualityIdx;
      setCurrentQuality(targetQualityIdx);
    }
  }, [preferredQuality, qualityLevels]);

  const autoPlayRef = useRef(autoPlay);
  useEffect(() => {
    autoPlayRef.current = autoPlay;
  }, [autoPlay]);

  // Proactively track episode changes and reset video.currentTime to target episode's saved time immediately
  useEffect(() => {
    if (!episodeSlug) return;
    if (prevEpisodeSlugRef.current && episodeSlug !== prevEpisodeSlugRef.current) {
      isEpisodeSwitchRef.current = true;
      // Force pause the video immediately so the old episode's audio/video stops playing
      if (videoRef.current && !videoRef.current.paused) {
        videoRef.current.pause();
      }
      setIsPlaying(false);

      const targetSaved =
        typeof initialTime === "number"
          ? initialTime
          : movieSlug && episodeSlug
          ? episodeProgressStore.get(movieSlug, episodeSlug, season || 1) || 0
          : 0;
      setCurrentTime(targetSaved);
      if (videoRef.current) {
        try {
          videoRef.current.currentTime = targetSaved;
        } catch {}
      }
    }
  }, [episodeSlug, movieSlug, season, initialTime]);

  const [prevEpisodeTransitioning, setPrevEpisodeTransitioning] = useState(isEpisodeTransitioning);
  if (isEpisodeTransitioning !== prevEpisodeTransitioning) {
    setPrevEpisodeTransitioning(isEpisodeTransitioning);
    if (isEpisodeTransitioning) {
      setIsPlaying(false);
    }
  }

  // Force pause video immediately whenever isEpisodeTransitioning turns on
  useEffect(() => {
    if (isEpisodeTransitioning && videoRef.current && !videoRef.current.paused) {
      videoRef.current.pause();
    }
  }, [isEpisodeTransitioning]);

  // 1. Initialize HLS.js or Native Video
  useEffect(() => {
    const video = videoRef.current;
    if (!video || !src) return;

    const sessionId = ++loadSessionIdRef.current;
    const wasFullscreen = Boolean(getFullscreenElement());

    const wasEpisodeSwitch =
      isEpisodeSwitchRef.current ||
      Boolean(episodeSlug && prevEpisodeSlugRef.current && episodeSlug !== prevEpisodeSlugRef.current);

    const isServerSwitch = Boolean(
      !wasEpisodeSwitch &&
      prevSrcRef.current &&
      src !== prevSrcRef.current
    );

    const targetEpisodeSavedTime = wasEpisodeSwitch
      ? (typeof initialTime === "number"
          ? initialTime
          : movieSlug && episodeSlug
          ? episodeProgressStore.get(movieSlug, episodeSlug, season || 1) || 0
          : typeof initialTimeRef.current === "number"
          ? initialTimeRef.current
          : 0)
      : isServerSwitch
      ? (typeof initialTime === "number"
          ? initialTime
          : (video && video.currentTime > 0 ? video.currentTime : initialTimeRef.current || 0))
      : Math.max(0, typeof initialTime === "number" ? initialTime : (initialTimeRef.current || 0));

    prevSrcRef.current = src;
    prevEpisodeSlugRef.current = episodeSlug;
    initialTimeRef.current = targetEpisodeSavedTime;
    initialTimeAppliedRef.current = false;

    setErrorMsg(null);
    setIsBuffering(true);
    setCurrentTime(targetEpisodeSavedTime);
    setDuration(0);
    setBuffered(0);
    setQualityLevels([]);
    setCurrentQuality(-1);
    syncMediaAudio(video);

    // Pre-emptively overwrite video currentTime to target initial time to prevent any browser
    // retention of previous episode timestamp on the shared video element
    try {
      video.currentTime = targetEpisodeSavedTime;
    } catch {}

    let hlsInstance: Hls | null = null;
    let networkRecoveryCount = 0;
    let mediaRecoveryCount = 0;

    if (Hls.isSupported()) {
      hlsInstance = new Hls({
        enableWorker: true,
        lowLatencyMode: false,
        backBufferLength: 90,
        ...(stripAds
          ? { pLoader: AdStripPlaylistLoader as unknown as HlsConfig["pLoader"] }
          : {}),
        ...(stripPng
          ? { fLoader: PngUnwrapFragmentLoader as unknown as HlsConfig["fLoader"] }
          : {}),
      });
      hlsRef.current = hlsInstance;

      hlsInstance.loadSource(src);
      hlsInstance.attachMedia(video);

      hlsInstance.on(Hls.Events.MANIFEST_PARSED, (_, data) => {
        // Keep isBuffering true until first frame arrives (loadeddata/canplay/playing)
        // Apply default playback rate
        if (video) {
          video.playbackRate = playbackRateRef.current;
        }

        // Restore fullscreen state if player was in fullscreen before episode switch
        if (wasFullscreen && !getFullscreenElement() && containerRef.current) {
          try {
            const reqFn =
              containerRef.current.requestFullscreen ||
              (containerRef.current as unknown as { webkitRequestFullscreen?: () => Promise<void> }).webkitRequestFullscreen ||
              (containerRef.current as unknown as { mozRequestFullScreen?: () => Promise<void> }).mozRequestFullScreen ||
              (containerRef.current as unknown as { msRequestFullscreen?: () => Promise<void> }).msRequestFullscreen;
            if (reqFn) {
              reqFn.call(containerRef.current).catch(() => {});
            }
          } catch {
            // Browser might require direct user gesture
          }
        }

        // Re-enforce audio state on manifest parsed
        syncMediaAudio(video);

        // Extract quality levels & auto-select preferred quality if available
        if (data.levels && data.levels.length > 0) {
          const levels: QualityLevel[] = data.levels.map((lvl, index) => ({
            height: lvl.height,
            bitrate: lvl.bitrate,
            label: lvl.height ? `${lvl.height}p` : `Chất lượng ${index + 1}`,
            index,
          }));
          setQualityLevels(levels);

          const targetQualityIdx = selectQualityLevel(levels, preferredQualityRef.current);
          if (hlsInstance) {
            if (targetQualityIdx !== -1) {
              hlsInstance.currentLevel = targetQualityIdx;
              setCurrentQuality(targetQualityIdx);
            } else {
              hlsInstance.currentLevel = -1;
              setCurrentQuality(-1);
            }
          }
        }

        // Apply authoritative initial resume position for target episode/source
        const seekTarget = Math.max(0, initialTimeRef.current || 0);
        try {
          video.currentTime = seekTarget;
        } catch {}
        setCurrentTime(seekTarget);
        initialTimeAppliedRef.current = true;
        isEpisodeSwitchRef.current = false;
        prevEpisodeSlugRef.current = episodeSlug;

        const shouldPlay = autoPlayRef.current || isServerSwitch;
        if (shouldPlay) {
          const playPromise = video.play();
          if (playPromise !== undefined) {
            playPromise
              .then(() => {
                setIsPlaying(true);
                onFinishEpisodeTransition?.(true);
              })
              .catch((err) => {
                // Autoplay blocked by browser policy (e.g. in fullscreen)
                console.warn("[CustomHlsPlayer] Autoplay was blocked by browser policy:", err);
                setIsPlaying(false);
                setShowControls(true);
                onFinishEpisodeTransition?.(true);
              });
          } else {
            onFinishEpisodeTransition?.(true);
          }
        } else {
          onFinishEpisodeTransition?.(true);
        }
      });

      hlsInstance.on(Hls.Events.ERROR, (_, data) => {
        if (sessionId !== loadSessionIdRef.current) return;
        if (data.fatal) {
          const httpCode = data.response?.code || 0;
          const isHardHttpFailure = httpCode === 403 || httpCode === 404 || httpCode === 410 || httpCode >= 500;
          const isManifestFail =
            data.details === Hls.ErrorDetails.MANIFEST_LOAD_ERROR ||
            data.details === Hls.ErrorDetails.MANIFEST_LOAD_TIMEOUT ||
            data.details === Hls.ErrorDetails.MANIFEST_PARSING_ERROR;

          switch (data.type) {
            case Hls.ErrorTypes.NETWORK_ERROR:
              if (isHardHttpFailure || isManifestFail || networkRecoveryCount >= 3) {
                console.warn("[HlsPlayer] Unrecoverable network error", data);
                setErrorMsg("Nguồn phát này đang gặp sự cố kết nối. Bạn có thể chọn nguồn khác ở nút Đổi nguồn.");
                onErrorRef.current?.(data.details || `Network error (${httpCode})`);
              } else {
                networkRecoveryCount++;
                console.warn(`[HlsPlayer] Fatal network error, retry ${networkRecoveryCount}/3...`, data);
                hlsInstance?.startLoad();
              }
              break;
            case Hls.ErrorTypes.MEDIA_ERROR:
              if (mediaRecoveryCount >= 3) {
                console.warn("[HlsPlayer] Repeated media error", data);
                setErrorMsg("Lỗi giải mã luồng video trên nguồn này. Bạn có thể chọn nguồn khác ở nút Đổi nguồn.");
                onErrorRef.current?.(data.details || "Media error");
              } else {
                mediaRecoveryCount++;
                console.warn(`[HlsPlayer] Fatal media error, recover ${mediaRecoveryCount}/3...`, data);
                hlsInstance?.recoverMediaError();
              }
              break;
            default:
              console.error("[HlsPlayer] Unrecoverable HLS error:", data);
              setErrorMsg("Không thể phát video từ nguồn này.");
              onErrorRef.current?.(data.details || "HLS error");
              break;
          }
        }
      });
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      // Native Safari/iOS support: route PNG-disguised streams through server streaming unwrapper
      const nativeSrc = stripPng
        ? src.startsWith("/api/hls-proxy")
          ? src.includes("proxySegments=1")
            ? src
            : `${src}&proxySegments=1&stripPng=1`
          : `/api/hls-proxy?url=${encodeURIComponent(src)}&proxySegments=1&stripPng=1`
        : src;
      video.src = nativeSrc;
      video.playbackRate = playbackRateRef.current;
      syncMediaAudio(video);
      video.addEventListener("loadedmetadata", () => {
        if (sessionId !== loadSessionIdRef.current) return;
        setIsBuffering(false);
        if (video) {
          video.playbackRate = playbackRateRef.current;
          syncMediaAudio(video);
        }
        if (wasFullscreen && !getFullscreenElement() && containerRef.current) {
          try {
            const reqFn =
              containerRef.current.requestFullscreen ||
              (containerRef.current as unknown as { webkitRequestFullscreen?: () => Promise<void> }).webkitRequestFullscreen;
            if (reqFn) {
              reqFn.call(containerRef.current).catch(() => {});
            }
          } catch {}
        }
        const nativeSeekTarget = Math.max(0, initialTimeRef.current || 0);
        try {
          video.currentTime = nativeSeekTarget;
        } catch {}
        setCurrentTime(nativeSeekTarget);
        initialTimeAppliedRef.current = true;
        isEpisodeSwitchRef.current = false;
        prevEpisodeSlugRef.current = episodeSlug;
        
        const shouldNativePlay = autoPlayRef.current || isServerSwitch;
        if (shouldNativePlay) {
          const playPromise = video.play();
          if (playPromise !== undefined) {
            playPromise
              .then(() => {
                setIsPlaying(true);
                onFinishEpisodeTransition?.(true);
              })
              .catch((err) => {
                console.warn("[CustomHlsPlayer] Native autoplay was blocked by browser policy:", err);
                setIsPlaying(false);
                setShowControls(true);
                onFinishEpisodeTransition?.(true);
              });
          } else {
            onFinishEpisodeTransition?.(true);
          }
        } else {
          onFinishEpisodeTransition?.(true);
        }
      });
    } else {
      setErrorMsg("Trình duyệt không hỗ trợ phát chuẩn video HLS.");
      onErrorRef.current?.("HLS unsupported");
    }

    return () => {
      if (hlsInstance) {
        hlsInstance.stopLoad();
        hlsInstance.detachMedia();
        hlsInstance.destroy();
        hlsRef.current = null;
      }
      if (video) {
        video.pause();
        video.removeAttribute("src");
        video.load();
      }
    };
    // HLS lifecycle is strictly tied to stream source (src).
    // playbackRate, preferredQuality, and autoPlay are decoupled via refs to prevent
    // destroying and recreating the active Hls instance during playback speed or quality changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [src, episodeSlug, stripPng, stripAds]);

  // Safety timeout: automatically dismiss episode transition overlay if still active after 8s
  useEffect(() => {
    if (isEpisodeTransitioning) {
      const timer = setTimeout(() => {
        onFinishEpisodeTransition?.(true);
      }, 8000);
      return () => clearTimeout(timer);
    }
  }, [isEpisodeTransitioning, onFinishEpisodeTransition]);

  // 2. Fullscreen Listener with Orientation Management
  useEffect(() => {
    const handleFsChange = () => {
      const isFs = Boolean(getFullscreenElement());
      setIsFullscreen(isFs);
      if (!isFs) {
        setIsLocked(false);
        setShowLockHint(false);
        setShowAudioMenu(false);
        if (lockHintTimerRef.current) {
          clearTimeout(lockHintTimerRef.current);
          lockHintTimerRef.current = null;
        }
        try {
          if (
            typeof window !== "undefined" &&
            window.screen?.orientation &&
            typeof (window.screen.orientation as unknown as { unlock?: () => void }).unlock === "function"
          ) {
            (window.screen.orientation as unknown as { unlock: () => void }).unlock();
          }
        } catch {
          // Ignored
        }
      }
    };
    document.addEventListener("fullscreenchange", handleFsChange);
    document.addEventListener("webkitfullscreenchange", handleFsChange);
    document.addEventListener("mozfullscreenchange", handleFsChange);
    document.addEventListener("MSFullscreenChange", handleFsChange);
    return () => {
      document.removeEventListener("fullscreenchange", handleFsChange);
      document.removeEventListener("webkitfullscreenchange", handleFsChange);
      document.removeEventListener("mozfullscreenchange", handleFsChange);
      document.removeEventListener("MSFullscreenChange", handleFsChange);
      try {
        if (
          typeof window !== "undefined" &&
          window.screen?.orientation &&
          typeof (window.screen.orientation as unknown as { unlock?: () => void }).unlock === "function"
        ) {
          (window.screen.orientation as unknown as { unlock: () => void }).unlock();
        }
      } catch {
        // Ignored
      }
    };
  }, []);

  // 3. Picture-in-Picture event listeners with Android Chromium rendering recovery
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const onEnterPip = () => setIsPip(true);
    const onLeavePip = () => {
      setIsPip(false);

      // Diagnostic lifecycle logging
      console.log("[PiP] leavepictureinpicture lifecycle check:", {
        isConnected: video.isConnected,
        paused: video.paused,
        currentTime: video.currentTime,
        readyState: video.readyState,
        videoWidth: video.videoWidth,
        videoHeight: video.videoHeight,
        src: video.src || "hls-stream",
        pipElement: document.pictureInPictureElement,
        fullscreenElement: getFullscreenElement(),
        parentElement: video.parentElement?.tagName,
      });

      // Recover video rendering surface on Android Chromium:
      // Force layout recalculation and compositor quad re-attachment
      void video.offsetHeight;
      const prevVis = video.style.visibility;
      video.style.visibility = "hidden";
      void video.offsetHeight;
      requestAnimationFrame(() => {
        video.style.visibility = prevVis;
        void video.offsetHeight;
        if (typeof window !== "undefined") {
          // Micro-scroll nudge to wake up Chromium compositor without shifting visual position
          window.scrollBy(0, 1);
          window.scrollBy(0, -1);
        }
      });

      // Ensure playback pipeline continues if unpaused
      if (!video.paused && video.readyState >= 2) {
        video.play().catch(() => {});
      }
    };

    video.addEventListener("enterpictureinpicture", onEnterPip);
    video.addEventListener("leavepictureinpicture", onLeavePip);

    return () => {
      video.removeEventListener("enterpictureinpicture", onEnterPip);
      video.removeEventListener("leavepictureinpicture", onLeavePip);
    };
  }, []);


  // 4. Play / Pause
  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }, []);

  // 5. Seek relative (+/- seconds)
  const seekRelative = useCallback((seconds: number) => {
    const video = videoRef.current;
    if (!video) return;
    const dur = video.duration || 0;
    video.currentTime = Math.min(Math.max(video.currentTime + seconds, 0), dur);
    triggerControls();
  }, [triggerControls]);

  // 6. Volume Change
  const handleVolumeChange = useCallback((newVol: number) => {
    const video = videoRef.current;
    if (!video) return;
    const clamped = Math.max(0, Math.min(1, newVol));
    video.volume = clamped;
    video.muted = clamped === 0;
    setVolume(clamped);
    setIsMuted(clamped === 0);
    triggerControls();
  }, [triggerControls]);

  const toggleMute = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (isMuted) {
      const restoredVol = volume === 0 ? 0.5 : volume;
      video.muted = false;
      video.volume = restoredVol;
      setIsMuted(false);
      setVolume(restoredVol);
    } else {
      video.muted = true;
      setIsMuted(true);
    }
    triggerControls();
  }, [isMuted, volume, triggerControls]);

  // 7. Picture-in-Picture Toggle
  const togglePiP = useCallback(async () => {
    const video = videoRef.current;
    if (!video || typeof document === "undefined" || !document.pictureInPictureEnabled) return;
    try {
      if (document.pictureInPictureElement) {
        await document.exitPictureInPicture();
      } else {
        await video.requestPictureInPicture();
      }
    } catch (err) {
      console.warn("[PiP] Toggle error:", err);
    }
  }, []);

  // 8. Fullscreen toggle with Cross-Browser and Mobile Landscape Support
  const toggleFullscreen = useCallback(async () => {
    const container = containerRef.current;
    const video = videoRef.current;
    if (!container) return;

    const fsElement = getFullscreenElement();
    try {
      if (!fsElement) {
        // Request fullscreen on container with vendor fallbacks
        const reqFn =
          container.requestFullscreen ||
          (container as unknown as { webkitRequestFullscreen?: () => Promise<void> }).webkitRequestFullscreen ||
          (container as unknown as { mozRequestFullScreen?: () => Promise<void> }).mozRequestFullScreen ||
          (container as unknown as { msRequestFullscreen?: () => Promise<void> }).msRequestFullscreen;

        if (reqFn) {
          await reqFn.call(container);
        } else if (video && (video as unknown as { webkitEnterFullscreen?: () => void }).webkitEnterFullscreen) {
          (video as unknown as { webkitEnterFullscreen: () => void }).webkitEnterFullscreen();
          return;
        }

        // Priority to Landscape on mobile devices if supported (non-blocking)
        try {
          if (
            typeof window !== "undefined" &&
            window.screen?.orientation &&
            typeof (window.screen.orientation as unknown as { lock?: (o: string) => Promise<void> }).lock === "function"
          ) {
            (window.screen.orientation as unknown as { lock: (o: string) => Promise<void> })
              .lock("landscape")
              .catch(() => {});
          }
        } catch {
          // Graceful fallback if device/browser disallows orientation lock
        }
      } else {
        const exitFn =
          document.exitFullscreen ||
          (document as unknown as { webkitExitFullscreen?: () => Promise<void> }).webkitExitFullscreen ||
          (document as unknown as { mozCancelFullScreen?: () => Promise<void> }).mozCancelFullScreen ||
          (document as unknown as { msExitFullscreen?: () => Promise<void> }).msExitFullscreen;

        if (exitFn) {
          await exitFn.call(document);
        }

        try {
          if (
            typeof window !== "undefined" &&
            window.screen?.orientation &&
            typeof (window.screen.orientation as unknown as { unlock?: () => void }).unlock === "function"
          ) {
            (window.screen.orientation as unknown as { unlock: () => void }).unlock();
          }
        } catch {
          // Ignored
        }
      }
    } catch (err) {
      console.warn("[Fullscreen] Toggle error:", err);
    }
  }, []);

  // Toggle between In-app Mini Player (Pop-up Lớn) and Detail Player (Màn hình chính)
  const handleToggleMini = useCallback(() => {
    if (isMiniRef.current) {
      if (onExpandRef.current) {
        onExpandRef.current();
      }
    } else {
      exitFullscreenSafely(videoRef.current);
      setIsFullscreen(false);
      if (onMinimizeRef.current) {
        onMinimizeRef.current();
      } else {
        togglePiP();
      }
    }
  }, [togglePiP]);

  // 9. Playback Speed
  const handlePlaybackRateChange = (rate: number) => {
    const video = videoRef.current;
    if (!video) return;
    video.playbackRate = rate;
    setPlaybackRate(rate);
    setShowSettings(false);
    triggerControls();
  };

  // 10. Quality Change
  const handleQualityChange = (levelIndex: number) => {
    if (hlsRef.current) {
      hlsRef.current.currentLevel = levelIndex; // -1 for auto
      setCurrentQuality(levelIndex);
    }
    setShowSettings(false);
    triggerControls();
  };

  // 11. Touch Gestures & Double-Tap Seek Disambiguation
  const touchState = useRef<{
    startX: number;
    startY: number;
    startTime: number;
    startVal: number;
    startCurrentTime: number;
    mode: "volume" | "brightness" | "seek" | "undecided";
    active: boolean;
    seekDelta: number;
    targetSeekTime: number;
  } | null>(null);
  const lastTouchEndTime = useRef<number>(0);
  const tapTimerRef = useRef<NodeJS.Timeout | null>(null);
  const lastTapRef = useRef<{ time: number; side: "left" | "right" } | null>(null);

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    if (isMini) return;
    const target = e.target as HTMLElement;
    if (target.closest("button, input, select, a, [role='button']")) {
      return;
    }

    if (isLocked) {
      // When locked, touching reveals the unlock button / hint
      showLockHintToast();
      return;
    }

    if (e.touches.length !== 1) return;
    const touch = e.touches[0];
    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return;

    const isRightSide = touch.clientX - rect.left >= rect.width / 2;
    const currentVideoTime = videoRef.current ? videoRef.current.currentTime : currentTime;
    touchState.current = {
      startX: touch.clientX,
      startY: touch.clientY,
      startTime: Date.now(),
      startVal: isRightSide ? volume : brightness,
      startCurrentTime: currentVideoTime,
      mode: "undecided",
      active: false,
      seekDelta: 0,
      targetSeekTime: currentVideoTime,
    };
  };

  const handleTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
    // Gestures (swipe to adjust volume, brightness, seek) are ONLY permitted in Fullscreen mode.
    if (!isFullscreen || isLocked || !touchState.current || e.touches.length !== 1) return;
    const touch = e.touches[0];
    const deltaX = touch.clientX - touchState.current.startX;
    const deltaY = touchState.current.startY - touch.clientY; // Upward is positive
    const absX = Math.abs(deltaX);
    const absY = Math.abs(deltaY);

    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return;

    if (!touchState.current.active) {
      // Require clear dominance and minimum threshold of 24px
      if (absY >= 24 && absY >= absX * 1.75) {
        const isRightSide = touchState.current.startX - rect.left >= rect.width / 2;
        touchState.current.mode = isRightSide ? "volume" : "brightness";
        touchState.current.active = true;
      } else if (absX >= 24 && absX >= absY * 1.75) {
        touchState.current.mode = "seek";
        touchState.current.active = true;
      } else {
        return; // Ambiguous or below threshold
      }
    }

    if (touchState.current.mode === "volume") {
      const sensitivity = Math.max(300, rect.height * 1.8);
      const step = deltaY / sensitivity;
      const nextVol = Math.max(0, Math.min(1, touchState.current.startVal + step));
      const video = videoRef.current;
      if (video) {
        video.volume = nextVol;
        video.muted = nextVol === 0;
      }
      setVolume(nextVol);
      setIsMuted(nextVol === 0);
      showGestureHud("volume", nextVol);
    } else if (touchState.current.mode === "brightness") {
      const sensitivity = Math.max(300, rect.height * 1.8);
      const step = deltaY / sensitivity;
      const nextBri = Math.max(0.2, Math.min(1, touchState.current.startVal + step));
      setBrightness(nextBri);
      showGestureHud("brightness", nextBri);
    } else if (touchState.current.mode === "seek") {
      const maxDelta = 90; // max +/- 90 seconds seek
      const stepSec = (deltaX / Math.max(260, rect.width)) * maxDelta;
      const clampedDelta = Math.max(-maxDelta, Math.min(maxDelta, stepSec));
      const dur = duration || (videoRef.current?.duration ?? 0);
      const targetTime = Math.max(0, Math.min(dur || 10000, touchState.current.startCurrentTime + clampedDelta));
      touchState.current.seekDelta = clampedDelta;
      touchState.current.targetSeekTime = targetTime;
      setSeekHud({ targetTime, delta: clampedDelta });
    }
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    lastTouchEndTime.current = Date.now();

    if (isLocked) {
      showLockHintToast();
      return;
    }

    if (!touchState.current) return;

    // If swipe was active (volume/brightness/seek), apply final change if seek, and do not trigger tap/double tap
    if (touchState.current.active) {
      if (isFullscreen && touchState.current.mode === "seek") {
        const finalSeekTime = touchState.current.targetSeekTime;
        const video = videoRef.current;
        if (video) {
          video.currentTime = finalSeekTime;
        }
        setCurrentTime(finalSeekTime);
        setSeekHud(null);
        triggerControls();
      }
      touchState.current = null;
      return;
    }

    setSeekHud(null);
    if (!isFullscreen) {
      setGestureHud(null);
    }

    // Determine if gesture is a clean TAP
    const changedTouch = e.changedTouches?.[0];
    const endX = changedTouch ? changedTouch.clientX : touchState.current.startX;
    const endY = changedTouch ? changedTouch.clientY : touchState.current.startY;
    const deltaX = endX - touchState.current.startX;
    const deltaY = endY - touchState.current.startY;
    const dist = Math.hypot(deltaX, deltaY);
    const elapsed = Date.now() - touchState.current.startTime;

    const isTap = dist <= 18 && elapsed <= 450;
    const startX = touchState.current.startX;
    touchState.current = null;

    if (!isTap) return;

    const rect = containerRef.current?.getBoundingClientRect();
    if (!rect) return;

    const isRightSide = startX - rect.left >= rect.width / 2;
    const tapSide: "left" | "right" = isRightSide ? "right" : "left";
    const now = Date.now();

    // Check if this tap is a DOUBLE TAP on the same side
    if (
      lastTapRef.current &&
      now - lastTapRef.current.time < 300 &&
      lastTapRef.current.side === tapSide
    ) {
      // Double tap confirmed! Cancel pending single tap immediately
      if (tapTimerRef.current) {
        clearTimeout(tapTimerRef.current);
        tapTimerRef.current = null;
      }
      lastTapRef.current = null;

      // Seek +/- skipSec
      if (tapSide === "left") {
        seekRelative(-skipSec);
        showDoubleTapFeedback("left", skipSec);
      } else {
        seekRelative(skipSec);
        showDoubleTapFeedback("right", skipSec);
      }
      return;
    }

    // First tap of a potential double-tap, or a single tap
    lastTapRef.current = { time: now, side: tapSide };
    if (tapTimerRef.current) clearTimeout(tapTimerRef.current);

    tapTimerRef.current = setTimeout(() => {
      // Confirmed SINGLE TAP!
      lastTapRef.current = null;

      setShowControls((prev) => {
        if (prev) {
          setShowSettings(false);
          setShowAudioMenu(false);
          if (hideControlsTimer.current) clearTimeout(hideControlsTimer.current);
          return false;
        } else {
          triggerControls();
          return true;
        }
      });
    }, 260);
  };

  const handleContainerClick = (e: React.MouseEvent) => {
    const target = e.target as HTMLElement;
    if (target.closest("button, input, select, a, [role='button']")) {
      return;
    }
    // Ignore synthetic mouse click following mobile touch
    if (Date.now() - lastTouchEndTime.current < 1000) {
      return;
    }
    if (isLocked) {
      showLockHintToast();
      return;
    }

    // Desktop click on video background toggles controls visibility; does NOT pause video
    setShowControls((prev) => {
      if (prev) {
        setShowSettings(false);
        setShowAudioMenu(false);
        if (hideControlsTimer.current) clearTimeout(hideControlsTimer.current);
        return false;
      } else {
        triggerControls();
        return true;
      }
    });
  };

  // 12. Desktop Keyboard Shortcuts — YouTube Style
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const activeEl = document.activeElement as HTMLElement | null;
      if (
        activeEl &&
        (["input", "textarea", "select"].includes(activeEl.tagName.toLowerCase()) ||
          activeEl.isContentEditable)
      ) {
        return;
      }

      if (isLocked) {
        if (e.key.toLowerCase() === "escape") {
          setIsLocked(false);
          setShowLockHint(false);
        }
        return;
      }

      switch (e.key.toLowerCase()) {
        case " ":
        case "k":
          e.preventDefault();
          togglePlay();
          break;
        case "j":
          e.preventDefault();
          seekRelative(-skipSec);
          showDoubleTapFeedback("left", skipSec);
          break;
        case "l":
          e.preventDefault();
          seekRelative(skipSec);
          showDoubleTapFeedback("right", skipSec);
          break;
        case "arrowleft":
          e.preventDefault();
          seekRelative(-skipSec);
          break;
        case "arrowright":
          e.preventDefault();
          seekRelative(skipSec);
          break;
        case "arrowup":
          e.preventDefault();
          handleVolumeChange(volume + 0.1);
          break;
        case "arrowdown":
          e.preventDefault();
          handleVolumeChange(volume - 0.1);
          break;
        case "f":
          e.preventDefault();
          toggleFullscreen();
          break;
        case "m":
          e.preventDefault();
          toggleMute();
          break;
        case "i":
        case "I":
          e.preventDefault();
          handleToggleMini();
          break;
        case "p":
          e.preventDefault();
          if (!isEpisodeTransitioning && hasPrevEpisode && onPrevEpisode) {
            onPrevEpisode();
          }
          break;
        case "n":
          e.preventDefault();
          if (!isEpisodeTransitioning && hasNextEpisode && onNextEpisode) {
            onNextEpisode();
          }
          break;
        case "escape":
          if (document.pictureInPictureElement) {
            document.exitPictureInPicture().catch(() => {});
          } else if (document.fullscreenElement) {
            document.exitFullscreen().catch(() => {});
          }
          break;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    volume,
    skipSec,
    isLocked,
    isEpisodeTransitioning,
    hasPrevEpisode,
    hasNextEpisode,
    onPrevEpisode,
    onNextEpisode,
    togglePlay,
    seekRelative,
    handleVolumeChange,
    toggleFullscreen,
    toggleMute,
    togglePiP,
    handleToggleMini,
    showDoubleTapFeedback,
  ]);

  // Video Time Update & Buffer Progress
  const handleTimeUpdate = () => {
    // Guard against emitting stale currentTime during episode transitions
    if (isEpisodeTransitioning || isEpisodeSwitchRef.current) return;
    const video = videoRef.current;
    if (!video) return;
    const cur = video.currentTime;
    const dur = video.duration || 0;
    setCurrentTime(cur);
    setDuration(dur);
    onTimeUpdate?.(cur, dur);

    // Compute buffer
    if (video.buffered.length > 0) {
      for (let i = video.buffered.length - 1; i >= 0; i--) {
        if (video.buffered.start(i) <= cur) {
          setBuffered((video.buffered.end(i) / (dur || 1)) * 100);
          break;
        }
      }
    }
  };

  const progressPercent = duration > 0 ? (currentTime / duration) * 100 : 0;

  return (
    <div
      ref={containerRef}
      onClick={isMini ? undefined : handleContainerClick}
      onMouseMove={() => {
        if (isMini) return;
        // Ignore synthetic mousemove following touch
        if (Date.now() - lastTouchEndTime.current < 1000) return;
        triggerControls();
      }}
      onMouseLeave={() => {
        if (isMini) return;
        // Ignore synthetic mouseleave triggered after touch events on mobile
        if (Date.now() - lastTouchEndTime.current < 2500) return;
        if (typeof window !== "undefined" && window.matchMedia("(pointer: coarse)").matches) {
          return;
        }
        if (isPlaying) setShowControls(false);
        setShowSettings(false);
      }}
      onTouchStart={isMini ? undefined : handleTouchStart}
      onTouchMove={isMini ? undefined : handleTouchMove}
      onTouchEnd={isMini ? undefined : handleTouchEnd}
      className={`group relative w-full ${
        isFullscreen
          ? "h-full rounded-none aspect-auto"
          : isMini
          ? "h-full rounded-none aspect-video"
          : "aspect-video rounded-2xl shadow-2xl shadow-black/80"
      } overflow-hidden bg-black select-none flex items-center justify-center font-sans touch-none`}
    >
      {/* Video Element */}
      <video
        ref={videoRef}
        poster={poster}
        preload="auto"
        playsInline
        onLoadedData={() => setIsBuffering(false)}
        onPlay={() => {
          setIsPlaying(true);
          setIsBuffering(false);
          onPlayingChange?.(true);
        }}
        onPause={() => {
          setIsPlaying(false);
          onPlayingChange?.(false);
        }}
        onWaiting={() => setIsBuffering(true)}
        onPlaying={() => {
          setIsBuffering(false);
          // Only dismiss transition when playback has genuinely started on the newly applied episode source
          if (!isEpisodeSwitchRef.current && initialTimeAppliedRef.current) {
            onFinishEpisodeTransition?.(true);
          }
        }}
        onCanPlay={() => {
          setIsBuffering(false);
        }}
        onTimeUpdate={handleTimeUpdate}
        onEnded={() => {
          setIsPlaying(false);
          onEnded?.();
        }}
        className="w-full h-full object-contain cursor-pointer"
      >
        {subtitles.map((sub, idx) => (
          <track
            key={`${sub.lang}-${sub.url}`}
            kind="subtitles"
            src={sub.url}
            srcLang={sub.lang}
            label={sub.label}
            default={idx === activeSubtitleIndex}
          />
        ))}
      </video>

      {/* Brightness Filter Overlay (Hardware/Eye-comfort simulation) */}
      <div
        className="absolute inset-0 pointer-events-none bg-black transition-opacity duration-75 z-[5]"
        style={{ opacity: Math.max(0, (1 - brightness) * 0.85) }}
        aria-hidden="true"
      />

      {/* Floating Unlock Button when LOCKED (Only in fullscreen and when hint is active) */}
      {!isMini && isLocked && showLockHint && (
        <div className="absolute top-4 left-4 z-40 animate-in fade-in duration-200">
          <button
            onClick={(e) => {
              e.stopPropagation();
              setIsLocked(false);
              setShowLockHint(false);
              if (lockHintTimerRef.current) clearTimeout(lockHintTimerRef.current);
              triggerControls();
            }}
            className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-black/90 hover:bg-violet-600 text-amber-400 hover:text-white border border-amber-500/50 shadow-2xl backdrop-blur-md text-xs font-semibold transition-all active:scale-95 cursor-pointer"
            title="Mở khóa màn hình"
            aria-label="Mở khóa màn hình"
          >
            <Unlock className="h-4 w-4" />
            <span>Màn hình đã khóa — Bấm để mở</span>
          </button>
        </div>
      )}

      {/* Source Switch Warning Toast */}
      {sourceSwitchWarning && (
        <div
          onTouchStart={handleWarningTouchStart}
          onTouchEnd={handleWarningTouchEnd}
          className="absolute top-4 inset-x-0 mx-auto w-fit max-w-[90%] pointer-events-auto z-40 animate-in fade-in slide-in-from-top-2 duration-200"
        >
          <div className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-zinc-950/95 backdrop-blur-md text-amber-300 text-xs font-medium border border-amber-500/40 shadow-2xl">
            <Info className="h-4 w-4 text-amber-400 shrink-0" />
            <span className="leading-tight">
              Thời gian giữa các bản Vietsub, Thuyết minh và Lồng tiếng có thể không đồng bộ. Bạn có thể tự điều chỉnh nếu cần.
            </span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                onDismissSourceWarning?.();
              }}
              className="ml-1 p-0.5 rounded-full hover:bg-white/20 text-zinc-400 hover:text-white transition-colors cursor-pointer"
              title="Đóng thông báo"
              aria-label="Đóng thông báo"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Double Tap Seek Feedback Overlay (Only in detail mode) */}
      {!isMini && doubleTapFeedback && (
        <div
          className={`absolute inset-y-0 flex items-center justify-center pointer-events-none z-30 transition-all duration-200 animate-in fade-in zoom-in-95 ${
            doubleTapFeedback.side === "left"
              ? "left-0 w-1/3 bg-gradient-to-r from-violet-600/20 to-transparent rounded-l-2xl"
              : "right-0 w-1/3 bg-gradient-to-l from-violet-600/20 to-transparent rounded-r-2xl"
          }`}
        >
          <div className="flex flex-col items-center gap-1.5 bg-black/80 backdrop-blur-md px-4 py-3 rounded-2xl border border-white/15 shadow-2xl text-white">
            {doubleTapFeedback.side === "left" ? (
              <>
                <RotateCcw className="h-6 w-6 text-violet-400 animate-pulse" />
                <span className="text-xs font-bold tracking-wider text-violet-200">
                  -{doubleTapFeedback.seconds}s
                </span>
              </>
            ) : (
              <>
                <RotateCw className="h-6 w-6 text-violet-400 animate-pulse" />
                <span className="text-xs font-bold tracking-wider text-violet-200">
                  +{doubleTapFeedback.seconds}s
                </span>
              </>
            )}
          </div>
        </div>
      )}

      {/* Gesture Feedback HUD Overlay (Volume / Brightness) (Only in Fullscreen mode) */}
      {isFullscreen && !isMini && gestureHud && !isLocked && (
        <div className="absolute inset-0 pointer-events-none flex items-center justify-center z-30 animate-in fade-in zoom-in-95 duration-150">
          <div className="flex flex-col items-center gap-2 rounded-2xl bg-black/80 backdrop-blur-md px-5 py-4 text-white shadow-2xl border border-white/10 min-w-[130px]">
            {gestureHud.type === "volume" ? (
              <>
                {gestureHud.value === 0 ? (
                  <VolumeX className="h-7 w-7 text-rose-400" />
                ) : (
                  <Volume2 className="h-7 w-7 text-violet-400" />
                )}
                <span className="text-xs font-bold">
                  Âm lượng {Math.round(gestureHud.value * 100)}%
                </span>
                <div className="h-1.5 w-24 rounded-full bg-white/20 overflow-hidden">
                  <div
                    className="h-full bg-violet-500 rounded-full"
                    style={{ width: `${Math.round(gestureHud.value * 100)}%` }}
                  />
                </div>
              </>
            ) : (
              <>
                <Sun className="h-7 w-7 text-amber-400" />
                <span className="text-xs font-bold">
                  Độ sáng {Math.round(gestureHud.value * 100)}%
                </span>
                <div className="h-1.5 w-24 rounded-full bg-white/20 overflow-hidden">
                  <div
                    className="h-full bg-amber-400 rounded-full"
                    style={{ width: `${Math.round(gestureHud.value * 100)}%` }}
                  />
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Horizontal Seek Gesture HUD Overlay (Only in Fullscreen mode) */}
      {isFullscreen && !isMini && seekHud && !isLocked && (
        <div className="absolute inset-0 pointer-events-none flex items-center justify-center z-30 animate-in fade-in zoom-in-95 duration-150">
          <div className="flex flex-col items-center gap-2 rounded-2xl bg-black/85 backdrop-blur-md px-6 py-4 text-white shadow-2xl border border-white/10 min-w-[150px]">
            {seekHud.delta >= 0 ? (
              <RotateCw className="h-8 w-8 text-violet-400" />
            ) : (
              <RotateCcw className="h-8 w-8 text-violet-400" />
            )}
            <div className="text-base font-bold tabular-nums">
              {formatTime(seekHud.targetTime)}
            </div>
            <div className="text-xs font-medium text-violet-300 tabular-nums">
              {seekHud.delta >= 0 ? `+${Math.round(seekHud.delta)}s` : `${Math.round(seekHud.delta)}s`}
            </div>
          </div>
        </div>
      )}

      {/* Episode Transition Overlay */}
      {isEpisodeTransitioning && (
        <div className="absolute inset-0 pointer-events-auto flex items-center justify-center bg-black/75 backdrop-blur-[3px] transition-all z-35">
          {isFullscreen && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                if (typeof document !== "undefined" && document.fullscreenElement) {
                  document.exitFullscreen().catch(() => {});
                }
              }}
              className="absolute top-4 right-4 sm:top-6 sm:right-6 flex items-center gap-2 px-3.5 py-2 rounded-xl bg-zinc-900/80 hover:bg-zinc-800 text-zinc-200 hover:text-white border border-white/10 text-xs sm:text-sm font-medium backdrop-blur-md transition-all cursor-pointer shadow-lg active:scale-95 z-50"
              title="Thoát toàn màn hình (Esc)"
              aria-label="Thoát toàn màn hình"
            >
              <X className="h-4 w-4" />
              <span>Thoát</span>
            </button>
          )}
          <div className="flex flex-col items-center gap-3 text-white px-6 py-4 rounded-2xl bg-zinc-950/80 border border-white/10 shadow-2xl">
            <Loader2 className="h-10 w-10 animate-spin text-violet-500" />
            <span className="text-sm font-medium text-zinc-200">Đang tối ưu nguồn phát...</span>
          </div>
        </div>
      )}

      {/* Buffering Spinner */}
      {isBuffering && !errorMsg && !isEpisodeTransitioning && (
        <div className="absolute inset-0 pointer-events-none flex items-center justify-center bg-black/30 backdrop-blur-[2px] transition-all z-10">
          <div className="flex flex-col items-center gap-2 text-white">
            <Loader2 className="h-10 w-10 animate-spin text-violet-500" />
            <span className="text-xs font-medium text-zinc-300">Đang tải video...</span>
          </div>
        </div>
      )}

      {/* Error Overlay */}
      {errorMsg && (
        <div className="absolute inset-0 flex flex-col items-center justify-center bg-zinc-950/90 text-white p-6 text-center space-y-3 z-30">
          <AlertCircle className="h-10 w-10 text-red-500" />
          <p className="text-sm font-semibold max-w-md">{errorMsg}</p>
          <div className="flex flex-wrap items-center justify-center gap-2.5">
            <button
              onClick={(e) => {
                e.stopPropagation();
                setErrorMsg(null);
                setIsBuffering(true);
                if (hlsRef.current) {
                  hlsRef.current.startLoad();
                } else if (videoRef.current) {
                  videoRef.current.load();
                }
                videoRef.current?.play().catch(() => {});
              }}
              className="rounded-xl bg-violet-600 px-4 py-2 text-xs font-bold hover:bg-violet-500 transition-all shadow-lg cursor-pointer"
            >
              Thử lại nguồn này
            </button>
          </div>
        </div>
      )}

      {/* Central 3-Button Controls [ PREV EP ] [ PLAY/PAUSE ] [ NEXT EP ] (Only in detail mode) */}
      {!isMini && showControls && !isLocked && !errorMsg && (
        <div className="absolute inset-0 m-auto flex items-center justify-center gap-6 sm:gap-10 pointer-events-none z-20">
          {/* Previous Episode Button */}
          <button
            onClick={(e) => {
              e.stopPropagation();
              if (!isEpisodeTransitioning && hasPrevEpisode && onPrevEpisode) onPrevEpisode();
            }}
            disabled={!hasPrevEpisode || isEpisodeTransitioning}
            className={`pointer-events-auto flex h-11 w-11 sm:h-13 sm:w-13 items-center justify-center rounded-full bg-black/60 backdrop-blur-md text-white border border-white/15 transition-all shadow-xl ${
              hasPrevEpisode && !isEpisodeTransitioning
                ? "hover:bg-violet-600/90 hover:scale-110 active:scale-95 cursor-pointer opacity-90 hover:opacity-100"
                : "opacity-35 cursor-not-allowed"
            }`}
            title={hasPrevEpisode ? "Tập trước (P)" : "Không có tập trước"}
            aria-label="Tập trước"
          >
            <SkipBack className="h-5 w-5 sm:h-6 sm:w-6 fill-current" />
          </button>

          {/* Dedicated Center Play/Pause Button */}
          <button
            onClick={(e) => {
              e.stopPropagation();
              if (!isEpisodeTransitioning) {
                togglePlay();
                triggerControls();
              }
            }}
            disabled={isEpisodeTransitioning}
            className={`pointer-events-auto flex h-16 w-16 sm:h-20 sm:w-20 items-center justify-center rounded-full bg-violet-600/90 hover:bg-violet-600 text-white shadow-2xl shadow-violet-600/50 hover:scale-110 active:scale-95 transition-all z-10 cursor-pointer ${
              isEpisodeTransitioning ? "pointer-events-none opacity-50" : ""
            }`}
            title={isPlaying ? "Tạm dừng (K / Space)" : "Phát (K / Space)"}
            aria-label={isPlaying ? "Tạm dừng" : "Phát"}
          >
            {isPlaying ? (
              <Pause className="h-8 w-8 sm:h-10 sm:w-10 fill-current" />
            ) : (
              <Play className="h-8 w-8 sm:h-10 sm:w-10 fill-current translate-x-0.5" />
            )}
          </button>

          {/* Next Episode Button */}
          <button
            onClick={(e) => {
              e.stopPropagation();
              if (!isEpisodeTransitioning && hasNextEpisode && onNextEpisode) onNextEpisode();
            }}
            disabled={!hasNextEpisode || isEpisodeTransitioning}
            className={`pointer-events-auto flex h-11 w-11 sm:h-13 sm:w-13 items-center justify-center rounded-full bg-black/60 backdrop-blur-md text-white border border-white/15 transition-all shadow-xl ${
              hasNextEpisode && !isEpisodeTransitioning
                ? "hover:bg-violet-600/90 hover:scale-110 active:scale-95 cursor-pointer opacity-90 hover:opacity-100"
                : "opacity-35 cursor-not-allowed"
            }`}
            title={hasNextEpisode ? "Tập tiếp theo (N)" : "Không có tập tiếp theo"}
            aria-label="Tập tiếp theo"
          >
            <SkipForward className="h-5 w-5 sm:h-6 sm:w-6 fill-current" />
          </button>
        </div>
      )}

      {/* Video Controls HUD (Only in detail mode) */}
      {!isMini && (
        <div
          className={`absolute inset-x-0 bottom-0 z-20 bg-gradient-to-t from-black/90 via-black/50 to-transparent p-3 sm:p-4 transition-opacity duration-300 ${
            showControls && !isLocked
              ? "opacity-100 pointer-events-auto"
              : "opacity-0 pointer-events-none"
          }`}
        >
        {/* Progress / Seek Bar */}
        <div className="relative mb-3 flex items-center group/bar cursor-pointer">
          <input
            type="range"
            min={0}
            max={duration || 100}
            step={0.1}
            value={currentTime}
            disabled={isLocked}
            onChange={(e) => {
              if (isLocked) return;
              const val = parseFloat(e.target.value);
              setCurrentTime(val);
              if (videoRef.current) videoRef.current.currentTime = val;
              triggerControls();
            }}
            className="absolute inset-0 w-full h-4 opacity-0 z-20 cursor-pointer disabled:cursor-not-allowed"
            aria-label="Thanh tiến trình phát video"
          />
          {/* Background Track */}
          <div className="w-full h-1.5 group-hover/bar:h-2.5 rounded-full bg-white/20 relative overflow-hidden transition-all">
            {/* Buffered Progress */}
            <div
              className="absolute left-0 top-0 bottom-0 bg-white/30 rounded-full"
              style={{ width: `${buffered}%` }}
            />
            {/* Played Progress */}
            <div
              className="absolute left-0 top-0 bottom-0 bg-gradient-to-r from-violet-600 to-indigo-500 rounded-full"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
          {/* Thumb */}
          <div
            className="absolute h-3.5 w-3.5 rounded-full bg-white shadow-md shadow-black/50 pointer-events-none transition-all group-hover/bar:scale-125 -translate-x-1/2"
            style={{ left: `${progressPercent}%` }}
          />
        </div>

        {/* Bottom Bar: Action Buttons & Metrics */}
        <div className="flex items-center justify-between gap-1 sm:gap-2 text-white min-w-0">
          {/* Left: Play/Pause, Prev Episode, Next Episode, Volume, Time */}
          <div className="flex items-center gap-0.5 sm:gap-1.5 shrink-0 min-w-0">
            {/* Play/Pause Button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                togglePlay();
              }}
              className="p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg hover:bg-white/10 transition-colors flex items-center justify-center cursor-pointer shrink-0"
              title={isPlaying ? "Tạm dừng (K / Space)" : "Phát (K / Space)"}
              aria-label={isPlaying ? "Tạm dừng" : "Phát"}
            >
              {isPlaying ? (
                <Pause className="h-4 w-4 sm:h-5 sm:w-5 fill-current" />
              ) : (
                <Play className="h-4 w-4 sm:h-5 sm:w-5 fill-current" />
              )}
            </button>

            {/* Previous Episode Button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                if (!isEpisodeTransitioning && hasPrevEpisode && onPrevEpisode) onPrevEpisode();
              }}
              disabled={!hasPrevEpisode || isEpisodeTransitioning}
              className={`p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg transition-colors flex items-center justify-center shrink-0 ${
                hasPrevEpisode && !isEpisodeTransitioning
                  ? "hover:bg-white/10 text-white cursor-pointer"
                  : "opacity-40 cursor-not-allowed text-zinc-500"
              }`}
              title={hasPrevEpisode ? "Tập trước (P)" : "Không có tập trước"}
              aria-label="Tập trước"
            >
              <SkipBack className="h-4 w-4 sm:h-5 sm:w-5 fill-current" />
            </button>

            {/* Next Episode Button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                if (!isEpisodeTransitioning && hasNextEpisode && onNextEpisode) onNextEpisode();
              }}
              disabled={!hasNextEpisode || isEpisodeTransitioning}
              className={`p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg transition-colors flex items-center justify-center shrink-0 ${
                hasNextEpisode && !isEpisodeTransitioning
                  ? "hover:bg-white/10 text-white cursor-pointer"
                  : "opacity-40 cursor-not-allowed text-zinc-500"
              }`}
              title={hasNextEpisode ? "Tập tiếp theo (N)" : "Không có tập tiếp theo"}
              aria-label="Tập tiếp theo"
            >
              <SkipForward className="h-4 w-4 sm:h-5 sm:w-5 fill-current" />
            </button>

            {/* Volume Control */}
            <div className="flex items-center gap-0.5 sm:gap-1 group/vol shrink-0">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  toggleMute();
                }}
                className="p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg hover:bg-white/10 transition-colors flex items-center justify-center cursor-pointer shrink-0"
                title="Bật/Tắt tiếng (M)"
                aria-label="Bật hoặc tắt âm thanh"
              >
                {isMuted || volume === 0 ? (
                  <VolumeX className="h-4 w-4 sm:h-5 sm:w-5 text-red-400" />
                ) : volume < 0.5 ? (
                  <Volume1 className="h-4 w-4 sm:h-5 sm:w-5" />
                ) : (
                  <Volume2 className="h-4 w-4 sm:h-5 sm:w-5" />
                )}
              </button>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={isMuted ? 0 : volume}
                onChange={(e) => {
                  e.stopPropagation();
                  handleVolumeChange(parseFloat(e.target.value));
                }}
                className="w-14 sm:w-16 h-1 rounded-lg bg-white/20 accent-violet-500 cursor-pointer hidden sm:block"
                aria-label="Thanh điều chỉnh âm lượng"
              />
            </div>

            {/* Time Indicator (Hidden on small mobile portrait < 420px to prevent control overflow) */}
            <div className="hidden min-[420px]:block text-[10px] sm:text-xs font-medium text-zinc-300 tabular-nums shrink-0 whitespace-nowrap ml-0.5">
              <span>{formatTime(currentTime)}</span>
              <span className="mx-1 text-zinc-500">/</span>
              <span>{formatTime(duration)}</span>
            </div>
          </div>

          {/* Right: Subtitle Toggle, Audio Switcher, Lock, PiP, Settings, Fullscreen */}
          <div className="flex items-center gap-0.5 sm:gap-1.5 shrink-0 relative">
            {/* Subtitle Quick Toggle (when WebVTT tracks are available, e.g. VSMOV) */}
            {!isMini && subtitles.length > 0 && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setActiveSubtitleIndex((prev) =>
                    prev >= subtitles.length - 1 ? -1 : prev + 1
                  );
                  triggerControls();
                }}
                className={`px-1.5 py-1 min-h-[32px] min-w-[32px] sm:min-h-[36px] rounded-lg transition-colors flex items-center gap-1 justify-center cursor-pointer shrink-0 ${
                  activeSubtitleIndex >= 0
                    ? "bg-violet-600/30 text-violet-300 border border-violet-500/40"
                    : "hover:bg-white/10 text-zinc-400 hover:text-white"
                }`}
                title={
                  activeSubtitleIndex >= 0
                    ? `Phụ đề: ${subtitles[activeSubtitleIndex]?.label || "Bật"}`
                    : "Bật phụ đề"
                }
                aria-label="Chuyển đổi phụ đề"
              >
                <Captions className="h-4 w-4 sm:h-5 sm:w-5" />
                <span className="hidden md:inline text-[11px] font-semibold">
                  {activeSubtitleIndex >= 0
                    ? subtitles[activeSubtitleIndex]?.label || "CC"
                    : "Tắt CC"}
                </span>
              </button>
            )}

            {/* Audio Track / Server Switcher Button - Available in normal & fullscreen when availableServers >= 2 */}
            {!isMini && availableServers && availableServers.length >= 2 && (
              <button
                ref={audioBtnRef}
                onClick={(e) => {
                  e.stopPropagation();
                  setShowAudioMenu((prev) => !prev);
                  setShowSettings(false);
                }}
                className={`px-2 py-1 min-h-[32px] min-w-[32px] sm:min-h-[36px] rounded-lg transition-colors flex items-center gap-1 justify-center cursor-pointer shrink-0 ${
                  showAudioMenu ? "bg-white/20 text-violet-400" : "hover:bg-white/10 text-zinc-300 hover:text-white"
                }`}
                title="Đổi bản Vietsub / Thuyết minh / Lồng tiếng"
                aria-label="Đổi bản dịch âm thanh"
              >
                <Languages className="h-4 w-4 sm:h-5 sm:w-5" />
                <span className="hidden md:inline text-[11px] font-semibold max-w-[90px] truncate">
                  {availableServers[activeServerIndex]?.name?.replace(/^#|\(.*?\)/g, "").trim() ||
                    availableServers[activeServerIndex]?.name ||
                    "Bản dịch"}
                </span>
              </button>
            )}

            {/* Lock Player Button - ONLY in fullscreen */}
            {isFullscreen && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setIsLocked(true);
                  setShowControls(false);
                  setShowSettings(false);
                  setShowAudioMenu(false);
                  showLockHintToast();
                }}
                className="p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg hover:bg-white/10 text-zinc-300 hover:text-white transition-colors flex items-center justify-center cursor-pointer shrink-0"
                title="Khóa màn hình (Tránh chạm nhầm)"
                aria-label="Khóa màn hình"
              >
                <Lock className="h-4 w-4 sm:h-5 sm:w-5" />
              </button>
            )}

            {/* In-app Mini Player (Pop-up Lớn) Minimize / Expand Button */}
            {(onMinimize || onExpand || supportsPip) && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  handleToggleMini();
                }}
                className={`p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg transition-colors flex items-center justify-center cursor-pointer shrink-0 ${
                  isMini
                    ? "bg-violet-600 text-white"
                    : "hover:bg-white/10 text-zinc-300 hover:text-white"
                }`}
                title={
                  isMini
                    ? "Phóng to trình phát (I)"
                    : onMinimize
                    ? "Thu nhỏ trình phát (Pop-up) (I)"
                    : isPip
                    ? "Thoát chế độ thu nhỏ (I)"
                    : "Thu nhỏ phát tiếp (I)"
                }
                aria-label={isMini ? "Phóng to trình phát" : "Thu nhỏ trình phát"}
              >
                <PictureInPicture className="h-4 w-4 sm:h-5 sm:w-5" />
              </button>
            )}

            {/* Settings Trigger */}
            <button
              ref={settingsBtnRef}
              onClick={(e) => {
                e.stopPropagation();
                updateSettingsCoords();
                setShowSettings(!showSettings);
                setShowAudioMenu(false);
              }}
              className={`p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg transition-colors flex items-center justify-center cursor-pointer shrink-0 ${
                showSettings ? "bg-white/20 text-violet-400" : "hover:bg-white/10 text-zinc-300"
              }`}
              title="Cài đặt phát video"
              aria-label="Cài đặt phát video"
            >
              <Settings className="h-4 w-4 sm:h-5 sm:w-5" />
            </button>

            {/* Fullscreen Button — Highest Priority Control */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                toggleFullscreen();
              }}
              className="p-1 sm:p-1.5 min-h-[32px] min-w-[32px] sm:min-h-[36px] sm:min-w-[36px] rounded-lg hover:bg-white/10 transition-colors flex items-center justify-center cursor-pointer shrink-0 text-white"
              title={isFullscreen ? "Thoát toàn màn hình (F)" : "Toàn màn hình (F)"}
              aria-label={isFullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}
            >
              {isFullscreen ? (
                <Minimize className="h-4 w-4 sm:h-5 sm:w-5" />
              ) : (
                <Maximize className="h-4 w-4 sm:h-5 sm:w-5" />
              )}
            </button>

            {/* Audio Track Switcher Popup (≥ 2 options) */}
            {!isMini && showAudioMenu && availableServers && availableServers.length >= 2 && (
              <div
                ref={audioMenuRef}
                onClick={(e) => e.stopPropagation()}
                className="absolute right-12 bottom-12 w-64 max-w-[calc(100vw-2rem)] rounded-2xl bg-zinc-900/95 border border-zinc-700/80 shadow-2xl p-3 space-y-2 z-30 backdrop-blur-xl text-xs animate-in fade-in zoom-in-95 duration-150"
              >
                <div className="font-semibold text-zinc-300 px-1 flex items-center justify-between">
                  <span>Bản dịch / Lồng tiếng</span>
                </div>
                <div className="space-y-1 max-h-48 overflow-y-auto pr-1">
                  {availableServers.map((srv, idx) => {
                    const isSelected = idx === activeServerIndex;
                    return (
                      <button
                        key={srv.index ?? idx}
                        disabled={isSelected}
                        onClick={() => {
                          if (!isSelected) {
                            onSwitchServer?.(idx);
                            setShowAudioMenu(false);
                            triggerControls();
                          }
                        }}
                        className={`w-full flex items-center justify-between px-2.5 py-2 rounded-xl text-left transition-all ${
                          isSelected
                            ? "bg-violet-600/30 text-violet-300 border border-violet-500/40 cursor-default font-semibold"
                            : "hover:bg-zinc-800 text-zinc-200 cursor-pointer active:scale-98"
                        }`}
                      >
                        <span className="truncate">{srv.name}</span>
                        {isSelected && <Check className="h-4 w-4 text-violet-400 shrink-0 ml-2" />}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Settings Menu Popup — Portaled in normal mode so it overflows cleanly without clipping */}
            {showSettings && (
              isFullscreen
                ? (
                  <div
                    ref={settingsMenuRef}
                    onClick={(e) => e.stopPropagation()}
                    className="absolute right-0 bottom-12 w-60 max-w-[calc(100vw-1.5rem)] max-h-[min(75vh,440px)] overflow-y-auto rounded-2xl bg-zinc-900/95 border border-zinc-700/80 shadow-2xl p-3 space-y-3 z-30 backdrop-blur-xl text-xs animate-in fade-in zoom-in-95 duration-150"
                  >
                    {/* Auto Next Episode Toggle */}
                    <div className="flex items-center justify-between px-1">
                      <span className="font-semibold text-zinc-300 text-[11px] sm:text-xs">
                        Tự phát tập tiếp theo:
                      </span>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={autoPlayNext}
                        onClick={(e) => {
                          e.stopPropagation();
                          onAutoPlayNextChange?.(!autoPlayNext);
                        }}
                        className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors cursor-pointer focus:outline-none ${
                          autoPlayNext ? "bg-violet-600" : "bg-zinc-700"
                        }`}
                        aria-label="Tự phát tập tiếp theo"
                        title="Tự phát tập tiếp theo"
                      >
                        <span
                          className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
                            autoPlayNext ? "translate-x-4" : "translate-x-1"
                          }`}
                        />
                      </button>
                    </div>

                    {/* Playback Speed */}
                    <div className="border-t border-zinc-800 pt-2">
                      <div className="font-semibold text-zinc-400 mb-1.5 px-1">Tốc độ phát:</div>
                      <div className="grid grid-cols-4 gap-1">
                        {[0.5, 0.75, 1, 1.25, 1.5, 1.75, 2].map((rate) => (
                          <button
                            key={rate}
                            onClick={() => handlePlaybackRateChange(rate)}
                            className={`px-1.5 py-1 rounded-md text-center text-[11px] transition-all cursor-pointer ${
                              playbackRate === rate
                                ? "bg-violet-600 text-white font-bold shadow"
                                : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
                            }`}
                          >
                            {rate}x
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Quality Options */}
                    {qualityLevels.length > 0 && (
                      <div className="border-t border-zinc-800 pt-2">
                        <div className="font-semibold text-zinc-400 mb-1.5 px-1">Độ phân giải:</div>
                        <div className="space-y-1 max-h-36 overflow-y-auto pr-1">
                          <button
                            onClick={() => handleQualityChange(-1)}
                            className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                              currentQuality === -1
                                ? "bg-violet-600 text-white font-bold"
                                : "hover:bg-zinc-800 text-zinc-300"
                            }`}
                          >
                            Tự động (Auto)
                          </button>
                          {qualityLevels.map((lvl) => (
                            <button
                              key={lvl.index}
                              onClick={() => handleQualityChange(lvl.index)}
                              className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                                currentQuality === lvl.index
                                  ? "bg-violet-600 text-white font-bold"
                                  : "hover:bg-zinc-800 text-zinc-300"
                              }`}
                            >
                              {lvl.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Subtitle Options */}
                    {subtitles.length > 0 && (
                      <div className="border-t border-zinc-800 pt-2">
                        <div className="font-semibold text-zinc-400 mb-1.5 px-1">Phụ đề (CC):</div>
                        <div className="space-y-1 max-h-32 overflow-y-auto pr-1">
                          <button
                            onClick={() => {
                              setActiveSubtitleIndex(-1);
                              setShowSettings(false);
                              triggerControls();
                            }}
                            className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                              activeSubtitleIndex === -1
                                ? "bg-violet-600 text-white font-bold"
                                : "hover:bg-zinc-800 text-zinc-300"
                            }`}
                          >
                            Tắt phụ đề
                          </button>
                          {subtitles.map((sub, idx) => (
                            <button
                              key={`${sub.lang}-${idx}`}
                              onClick={() => {
                                setActiveSubtitleIndex(idx);
                                setShowSettings(false);
                                triggerControls();
                              }}
                              className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                                activeSubtitleIndex === idx
                                  ? "bg-violet-600 text-white font-bold"
                                  : "hover:bg-zinc-800 text-zinc-300"
                              }`}
                            >
                              {sub.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )
                : typeof document !== "undefined"
                ? createPortal(
                  <div
                    ref={settingsMenuRef}
                    onClick={(e) => e.stopPropagation()}
                    style={{
                      position: "fixed",
                      bottom: `${settingsCoords.bottom}px`,
                      right: `${settingsCoords.right}px`,
                      zIndex: 99999,
                    }}
                    className="w-60 max-w-[calc(100vw-1.5rem)] max-h-[min(75vh,440px)] overflow-y-auto rounded-2xl bg-zinc-900/95 border border-zinc-700/80 shadow-2xl p-3 space-y-3 backdrop-blur-xl text-xs animate-in fade-in zoom-in-95 duration-150"
                  >
                    {/* Auto Next Episode Toggle */}
                    <div className="flex items-center justify-between px-1">
                      <span className="font-semibold text-zinc-300 text-[11px] sm:text-xs">
                        Tự phát tập tiếp theo:
                      </span>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={autoPlayNext}
                        onClick={(e) => {
                          e.stopPropagation();
                          onAutoPlayNextChange?.(!autoPlayNext);
                        }}
                        className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors cursor-pointer focus:outline-none ${
                          autoPlayNext ? "bg-violet-600" : "bg-zinc-700"
                        }`}
                        aria-label="Tự phát tập tiếp theo"
                        title="Tự phát tập tiếp theo"
                      >
                        <span
                          className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
                            autoPlayNext ? "translate-x-4" : "translate-x-1"
                          }`}
                        />
                      </button>
                    </div>

                    {/* Playback Speed */}
                    <div className="border-t border-zinc-800 pt-2">
                      <div className="font-semibold text-zinc-400 mb-1.5 px-1">Tốc độ phát:</div>
                      <div className="grid grid-cols-4 gap-1">
                        {[0.5, 0.75, 1, 1.25, 1.5, 1.75, 2].map((rate) => (
                          <button
                            key={rate}
                            onClick={() => handlePlaybackRateChange(rate)}
                            className={`px-1.5 py-1 rounded-md text-center text-[11px] transition-all cursor-pointer ${
                              playbackRate === rate
                                ? "bg-violet-600 text-white font-bold shadow"
                                : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
                            }`}
                          >
                            {rate}x
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Quality Options */}
                    {qualityLevels.length > 0 && (
                      <div className="border-t border-zinc-800 pt-2">
                        <div className="font-semibold text-zinc-400 mb-1.5 px-1">Độ phân giải:</div>
                        <div className="space-y-1 max-h-36 overflow-y-auto pr-1">
                          <button
                            onClick={() => handleQualityChange(-1)}
                            className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                              currentQuality === -1
                                ? "bg-violet-600 text-white font-bold"
                                : "hover:bg-zinc-800 text-zinc-300"
                            }`}
                          >
                            Tự động (Auto)
                          </button>
                          {qualityLevels.map((lvl) => (
                            <button
                              key={lvl.index}
                              onClick={() => handleQualityChange(lvl.index)}
                              className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                                currentQuality === lvl.index
                                  ? "bg-violet-600 text-white font-bold"
                                  : "hover:bg-zinc-800 text-zinc-300"
                              }`}
                            >
                              {lvl.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Subtitle Options */}
                    {subtitles.length > 0 && (
                      <div className="border-t border-zinc-800 pt-2">
                        <div className="font-semibold text-zinc-400 mb-1.5 px-1">Phụ đề (CC):</div>
                        <div className="space-y-1 max-h-32 overflow-y-auto pr-1">
                          <button
                            onClick={() => {
                              setActiveSubtitleIndex(-1);
                              setShowSettings(false);
                              triggerControls();
                            }}
                            className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                              activeSubtitleIndex === -1
                                ? "bg-violet-600 text-white font-bold"
                                : "hover:bg-zinc-800 text-zinc-300"
                            }`}
                          >
                            Tắt phụ đề
                          </button>
                          {subtitles.map((sub, idx) => (
                            <button
                              key={`${sub.lang}-${idx}`}
                              onClick={() => {
                                setActiveSubtitleIndex(idx);
                                setShowSettings(false);
                                triggerControls();
                              }}
                              className={`w-full text-left px-2 py-1 rounded-md transition-all cursor-pointer ${
                                activeSubtitleIndex === idx
                                  ? "bg-violet-600 text-white font-bold"
                                  : "hover:bg-zinc-800 text-zinc-300"
                              }`}
                            >
                              {sub.label}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>,
                  document.body
                )
                : null
            )}
          </div>
        </div>
      </div>
      )}
    </div>
  );
}
