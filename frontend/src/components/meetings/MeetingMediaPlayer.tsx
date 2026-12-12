"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  FileAudio,
  FileVideo,
  Loader2,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Meeting } from "../../types/api";
import { formatPlaybackTime } from "../transcription/transcriptSync";

export interface MediaSeekRequest {
  time: number;
  seq: number;
  autoPlay?: boolean;
}

interface MeetingMediaPlayerProps {
  meeting: Meeting;
  mediaUrl: string | null;
  isLoadingMedia: boolean;
  mediaError: string | null;
  isAudioFallback?: boolean;
  onRequestAudioFallback?: () => void;
  onRetryLoadMedia: () => void;
  /** Optional fallback duration (e.g. transcript duration or meeting metadata duration). */
  fallbackDurationSeconds?: number | null;
  /** Imperative seek command triggered by clicking a transcript segment or chapter. */
  seekRequest: MediaSeekRequest | null;
  onTimeUpdate: (currentTime: number) => void;
  onPlayingChange?: (playing: boolean) => void;
}

const PLAYBACK_RATES = [0.75, 1, 1.25, 1.5, 2] as const;

/**
 * Fireflies-inspired docked bottom Audio/Video Media Player for Meeting Details.
 *
 * - Real HTML5 `<audio>` / `<video>` playback when a recording is attached
 * - Accurate seek scrubber, skip ±10s, playback speed, mute/volume, and time clock
 * - Bidirectional sync via `onTimeUpdate` (player → transcript) and `seekRequest`
 *   (transcript/chapter → player)
 * - Honest, non-deceptive placeholder bar when a meeting has no audio/video source
 */
export function MeetingMediaPlayer({
  meeting,
  mediaUrl,
  isLoadingMedia,
  mediaError,
  isAudioFallback = false,
  onRequestAudioFallback,
  onRetryLoadMedia,
  fallbackDurationSeconds = null,
  seekRequest,
  onTimeUpdate,
  onPlayingChange,
}: MeetingMediaPlayerProps) {
  const mediaRef = useRef<HTMLMediaElement | null>(null);
  const hasRealMediaDurationRef = useRef(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState<number>(
    fallbackDurationSeconds ?? meeting.duration ?? 0
  );
  const [playbackRate, setPlaybackRate] = useState<number>(1);
  const [volume, setVolume] = useState<number>(1);
  const [isMuted, setIsMuted] = useState(false);
  const [videoExpanded, setVideoExpanded] = useState(false);
  const [playbackError, setPlaybackError] = useState<string | null>(null);

  const isVideo = meeting.file_type === "video" && !isAudioFallback;
  const effectiveDuration =
    duration > 0 ? duration : fallbackDurationSeconds ?? meeting.duration ?? 0;

  // Reset local clock ONLY when switching meetings or receiving a brand-new media URL
  useEffect(() => {
    hasRealMediaDurationRef.current = false;
    setIsPlaying(false);
    setCurrentTime(0);
    setDuration(fallbackDurationSeconds ?? meeting.duration ?? 0);
    setPlaybackError(null);
    onPlayingChange?.(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [meeting.id, mediaUrl]);

  // Apply metadata/transcript duration updates without interrupting active playback
  useEffect(() => {
    if (!hasRealMediaDurationRef.current) {
      const nextFallback = fallbackDurationSeconds ?? meeting.duration ?? 0;
      if (nextFallback > 0) {
        setDuration(nextFallback);
      }
    }
  }, [fallbackDurationSeconds, meeting.duration]);

  // Apply external seek requests (e.g. clicking a transcript segment or chapter)
  useEffect(() => {
    if (!seekRequest) return;
    const clampedTarget = Math.max(
      0,
      effectiveDuration > 0
        ? Math.min(seekRequest.time, effectiveDuration)
        : seekRequest.time
    );

    setCurrentTime(clampedTarget);
    onTimeUpdate(clampedTarget);

    const el = mediaRef.current;
    if (!el || !mediaUrl) return;

    try {
      el.currentTime = clampedTarget;
      if (seekRequest.autoPlay) {
        const playPromise = el.play();
        if (playPromise && typeof playPromise.catch === "function") {
          playPromise.catch(() => {
            // Autoplay may be blocked by browser policy; position is still synced
          });
        }
      }
    } catch {
      // Media metadata may still be loading; loadedmetadata handler will sync if needed
    }
  }, [seekRequest, effectiveDuration, mediaUrl, onTimeUpdate]);

  const handleTogglePlay = async () => {
    const el = mediaRef.current;
    if (!el || !mediaUrl) return;
    setPlaybackError(null);

    if (el.paused) {
      try {
        await el.play();
      } catch {
        setPlaybackError(
          "Your browser could not start playback for this media format."
        );
      }
    } else {
      el.pause();
    }
  };

  const handleSeek = (nextTime: number) => {
    const clamped = Math.max(
      0,
      effectiveDuration > 0 ? Math.min(nextTime, effectiveDuration) : nextTime
    );
    setCurrentTime(clamped);
    onTimeUpdate(clamped);
    if (mediaRef.current) {
      mediaRef.current.currentTime = clamped;
    }
  };

  const handleSkip = (deltaSeconds: number) => {
    handleSeek(currentTime + deltaSeconds);
  };

  const handleCyclePlaybackRate = () => {
    const currentIdx = PLAYBACK_RATES.indexOf(
      playbackRate as (typeof PLAYBACK_RATES)[number]
    );
    const nextRate = PLAYBACK_RATES[(currentIdx + 1) % PLAYBACK_RATES.length];
    setPlaybackRate(nextRate);
    if (mediaRef.current) {
      mediaRef.current.playbackRate = nextRate;
    }
  };

  const handleVolumeChange = (nextVolume: number) => {
    const clamped = Math.max(0, Math.min(1, nextVolume));
    setVolume(clamped);
    setIsMuted(clamped === 0);
    if (mediaRef.current) {
      mediaRef.current.volume = clamped;
      mediaRef.current.muted = clamped === 0;
    }
  };

  const handleToggleMute = () => {
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    if (mediaRef.current) {
      mediaRef.current.muted = nextMuted;
    }
  };

  // Honest placeholder state when meeting has NO audio/video recording attached
  if (!meeting.has_recording) {
    return (
      <section
        aria-label="Meeting media player"
        className="sticky bottom-0 z-20 rounded-xl border border-[#EAECEF] bg-white px-5 py-3.5 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F5F6F8] text-[#9CA3AF]">
              <FileAudio className="h-4 w-4" />
            </span>
            <div>
              <p className="text-xs font-semibold text-[#374151]">
                No audio or video recording attached
              </p>
              <p className="mt-0.5 text-xs text-[#6B7280]">
                Playback controls are unavailable for transcript-only or manual meetings.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-[#9CA3AF] font-mono tabular-nums">
            <span>00:00</span>
            <span>/</span>
            <span>{formatPlaybackTime(effectiveDuration)}</span>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section
      aria-label="Meeting media player"
      className="sticky bottom-0 z-20 overflow-hidden rounded-xl border border-[#EAECEF] bg-white shadow-sm"
    >
      {/* Hidden Audio or Toggleable Video Element */}
      {mediaUrl ? (
        isVideo ? (
          <div
            className={
              videoExpanded
                ? "border-b border-[#EAECEF] bg-[#0F172A] px-4 py-3"
                : "sr-only"
            }
          >
            <video
              key={mediaUrl}
              ref={(node) => {
                mediaRef.current = node;
              }}
              src={mediaUrl}
              playsInline
              preload="metadata"
              onLoadedMetadata={(e) => {
                const dur = e.currentTarget.duration;
                if (Number.isFinite(dur) && dur > 0) {
                  hasRealMediaDurationRef.current = true;
                  setDuration(dur);
                }
                e.currentTarget.playbackRate = playbackRate;
                e.currentTarget.volume = volume;
                e.currentTarget.muted = isMuted;
                setPlaybackError(null);
              }}
              onDurationChange={(e) => {
                const dur = e.currentTarget.duration;
                if (Number.isFinite(dur) && dur > 0) {
                  hasRealMediaDurationRef.current = true;
                  setDuration(dur);
                }
              }}
              onTimeUpdate={(e) => {
                const t = e.currentTarget.currentTime;
                setCurrentTime(t);
                onTimeUpdate(t);
              }}
              onPlay={() => {
                setIsPlaying(true);
                onPlayingChange?.(true);
              }}
              onPause={() => {
                setIsPlaying(false);
                onPlayingChange?.(false);
              }}
              onEnded={() => {
                setIsPlaying(false);
                onPlayingChange?.(false);
              }}
              onError={() => {
                if (!isAudioFallback && onRequestAudioFallback) {
                  onRequestAudioFallback();
                  return;
                }
                setPlaybackError(
                  "Unable to decode this video recording in the browser."
                );
              }}
              className="mx-auto max-h-64 w-full max-w-2xl rounded-lg bg-black object-contain"
            />
          </div>
        ) : (
          <audio
            key={mediaUrl}
            ref={(node) => {
              mediaRef.current = node;
            }}
            src={mediaUrl}
            preload="metadata"
            onLoadedMetadata={(e) => {
              const dur = e.currentTarget.duration;
              if (Number.isFinite(dur) && dur > 0) {
                hasRealMediaDurationRef.current = true;
                setDuration(dur);
              }
              e.currentTarget.playbackRate = playbackRate;
              e.currentTarget.volume = volume;
              e.currentTarget.muted = isMuted;
              setPlaybackError(null);
            }}
            onDurationChange={(e) => {
              const dur = e.currentTarget.duration;
              if (Number.isFinite(dur) && dur > 0) {
                hasRealMediaDurationRef.current = true;
                setDuration(dur);
              }
            }}
            onTimeUpdate={(e) => {
              const t = e.currentTarget.currentTime;
              setCurrentTime(t);
              onTimeUpdate(t);
            }}
            onPlay={() => {
              setIsPlaying(true);
              onPlayingChange?.(true);
            }}
            onPause={() => {
              setIsPlaying(false);
              onPlayingChange?.(false);
            }}
            onEnded={() => {
              setIsPlaying(false);
              onPlayingChange?.(false);
            }}
            onError={() => {
              if (!isAudioFallback && onRequestAudioFallback) {
                onRequestAudioFallback();
                return;
              }
              setPlaybackError(
                "Unable to decode this audio recording in the browser."
              );
            }}
            className="hidden"
          />
        )
      ) : null}

      {/* Loading / Error Notices */}
      {mediaError || playbackError ? (
        <div className="flex items-center justify-between gap-3 border-b border-red-100 bg-red-50/70 px-5 py-2 text-xs text-red-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-3.5 w-3.5 shrink-0 text-red-600" />
            <span>{mediaError || playbackError}</span>
          </div>
          <button
            type="button"
            onClick={() => {
              setPlaybackError(null);
              onRetryLoadMedia();
            }}
            className="inline-flex items-center gap-1 font-medium text-red-700 underline hover:text-red-900 cursor-pointer"
          >
            <RefreshCw className="h-3 w-3" />
            <span>Retry</span>
          </button>
        </div>
      ) : null}

      {/* Docked Fireflies-Style Control Bar */}
      <div className="flex flex-col gap-2.5 px-5 py-3">
        {/* Interactive Seek Bar */}
        <div className="flex items-center gap-3">
          <span className="w-12 shrink-0 font-mono text-[11px] font-medium text-[#374151] tabular-nums">
            {formatPlaybackTime(currentTime)}
          </span>

          <div className="relative flex flex-1 items-center">
            <input
              type="range"
              min={0}
              max={effectiveDuration > 0 ? effectiveDuration : 100}
              step={0.1}
              value={Math.min(currentTime, effectiveDuration > 0 ? effectiveDuration : 100)}
              disabled={!mediaUrl || isLoadingMedia || effectiveDuration <= 0}
              onChange={(e) => handleSeek(Number(e.target.value))}
              aria-label="Seek recording timeline"
              className="h-1.5 w-full cursor-pointer rounded-full bg-[#EAECEF] accent-[#6346FF] disabled:cursor-not-allowed disabled:opacity-50"
            />
          </div>

          <span className="w-12 shrink-0 text-right font-mono text-[11px] text-[#6B7280] tabular-nums">
            {formatPlaybackTime(effectiveDuration)}
          </span>
        </div>

        {/* Transport Controls, Recording Info, Speed & Volume */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Left: File label */}
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F1FF] text-[#6346FF]">
              {isVideo ? (
                <FileVideo className="h-4 w-4" />
              ) : (
                <FileAudio className="h-4 w-4" />
              )}
            </span>
            <div className="min-w-0">
              <p className="max-w-[180px] truncate text-xs font-medium text-[#111827] sm:max-w-[240px]">
                {meeting.original_filename || meeting.title}
              </p>
              <p className="text-[11px] text-[#6B7280]">
                {isLoadingMedia
                  ? isAudioFallback
                    ? "Preparing compatible audio..."
                    : "Loading recording..."
                  : isAudioFallback
                    ? "Audio playback mode"
                    : isVideo
                      ? "Video recording"
                      : "Audio recording"}
              </p>
            </div>
          </div>

          {/* Center: Skip Back, Play/Pause, Skip Forward */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!mediaUrl || isLoadingMedia}
              onClick={() => handleSkip(-10)}
              aria-label="Rewind 10 seconds"
              title="Back 10s"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#4B5563] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] disabled:cursor-not-allowed disabled:opacity-40 cursor-pointer"
            >
              <RotateCcw className="h-4 w-4" />
            </button>

            <button
              type="button"
              disabled={!mediaUrl || isLoadingMedia}
              onClick={() => void handleTogglePlay()}
              aria-label={isPlaying ? "Pause recording" : "Play recording"}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-[#6346FF] text-white transition-colors hover:bg-[#5235F0] disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
            >
              {isLoadingMedia ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : isPlaying ? (
                <Pause className="h-4 w-4" />
              ) : (
                <Play className="ml-0.5 h-4 w-4" />
              )}
            </button>

            <button
              type="button"
              disabled={!mediaUrl || isLoadingMedia}
              onClick={() => handleSkip(10)}
              aria-label="Forward 10 seconds"
              title="Forward 10s"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#4B5563] transition-colors hover:bg-[#F5F6F8] hover:text-[#111827] disabled:cursor-not-allowed disabled:opacity-40 cursor-pointer"
            >
              <RotateCw className="h-4 w-4" />
            </button>
          </div>

          {/* Right: Speed, Video Preview Toggle, Volume */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!mediaUrl || isLoadingMedia}
              onClick={handleCyclePlaybackRate}
              aria-label={`Playback speed ${playbackRate}x`}
              title="Change playback speed"
              className="rounded-md border border-[#EAECEF] bg-[#FAFAFC] px-2 py-1 font-mono text-[11px] font-medium text-[#374151] transition-colors hover:bg-[#F1F2F6] disabled:opacity-50 tabular-nums cursor-pointer"
            >
              {playbackRate}x
            </button>

            {isVideo && mediaUrl ? (
              <button
                type="button"
                onClick={() => setVideoExpanded((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded-md border border-[#EAECEF] bg-white px-2 py-1 text-[11px] font-medium text-[#374151] transition-colors hover:bg-[#F5F6F8] whitespace-nowrap cursor-pointer"
              >
                <span>{videoExpanded ? "Hide video" : "Show video"}</span>
                {videoExpanded ? (
                  <ChevronDown className="h-3 w-3" />
                ) : (
                  <ChevronUp className="h-3 w-3" />
                )}
              </button>
            ) : null}

            <div className="hidden items-center gap-1.5 sm:flex">
              <button
                type="button"
                onClick={handleToggleMute}
                aria-label={isMuted ? "Unmute audio" : "Mute audio"}
                className="rounded-md p-1 text-[#6B7280] hover:bg-[#F5F6F8] hover:text-[#111827] cursor-pointer"
              >
                {isMuted || volume === 0 ? (
                  <VolumeX className="h-4 w-4" />
                ) : (
                  <Volume2 className="h-4 w-4" />
                )}
              </button>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={isMuted ? 0 : volume}
                onChange={(e) => handleVolumeChange(Number(e.target.value))}
                aria-label="Volume"
                className="h-1 w-16 cursor-pointer accent-[#6346FF]"
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
