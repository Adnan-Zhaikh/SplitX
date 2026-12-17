"use client";

import { useEffect, useRef, useState, type ChangeEvent } from "react";
import {
  AlertCircle,
  Check,
  ImagePlus,
  Palette,
  RotateCcw,
  Save,
  Upload,
} from "lucide-react";
import Button from "@/components/common/Button";
import {
  AVATAR_CATALOG,
  createCustomAvatar,
  createPresetAvatar,
  DEFAULT_AVATAR_ID,
  getAvatarLabel,
  getDefaultAvatar,
  isSameAvatar,
} from "./avatarData";
import { UserAvatar } from "./UserAvatar";
import type { AvatarSelection, Sourced, ToastTone, UserProfile } from "./types";
import { cn } from "./utils";

const MAX_AVATAR_BYTES = 2 * 1024 * 1024;
const ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

interface AvatarGalleryProps {
  profile: UserProfile;
  onSave: (avatar: AvatarSelection) => Promise<Sourced<UserProfile>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
  className?: string;
}

export function AvatarGallery({
  profile,
  onSave,
  onNotify,
  className,
}: AvatarGalleryProps) {
  const [pending, setPending] = useState<AvatarSelection>(profile.avatar);
  const [uploadError, setUploadError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saving, setSaving] = useState(false);
  const [readingFile, setReadingFile] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setPending(profile.avatar);
  }, [profile.avatar]);

  const isDirty = !isSameAvatar(pending, profile.avatar);
  const isDefaultPending =
    pending.type === "preset" && pending.avatarId === DEFAULT_AVATAR_ID;
  const isDefaultSaved =
    profile.avatar.type === "preset" && profile.avatar.avatarId === DEFAULT_AVATAR_ID;

  const selectPreset = (id: string) => {
    setPending(createPresetAvatar(id));
    setUploadError("");
    setSaveError("");
  };

  const resetToDefault = () => {
    setPending(getDefaultAvatar());
    setUploadError("");
    setSaveError("");
  };

  const openFilePicker = () => {
    fileInputRef.current?.click();
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setUploadError("");
    setSaveError("");

    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      setUploadError("Use a PNG, JPG or WebP image.");
      return;
    }
    if (file.size === 0) {
      setUploadError("This file is empty. Choose another image.");
      return;
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setUploadError("Image is too large. The maximum size is 2 MB.");
      return;
    }

    setReadingFile(true);
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string" && reader.result) {
        setPending(createCustomAvatar(reader.result));
      } else {
        setUploadError("Could not read that image. Try another file.");
      }
    };
    reader.onerror = () => {
      setUploadError("Could not read that image. Try another file.");
    };
    reader.onloadend = () => {
      setReadingFile(false);
    };
    reader.readAsDataURL(file);
  };

  const handleSave = async () => {
    if (!isDirty || saving || readingFile) return;
    setSaving(true);
    setSaveError("");
    try {
      const result = await onSave(pending);
      onNotify?.(
        result.source === "api"
          ? "Avatar updated."
          : "Avatar saved on this device in preview mode. Backend sync is pending.",
        result.source === "api" ? "success" : "info",
      );
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "Could not save your avatar right now. Nothing was changed.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section
      id="avatar-gallery"
      className={cn(
        "scroll-mt-24 rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6",
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
            <Palette className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-lg font-bold tracking-tight text-[var(--profile-text)]">
              Choose your avatar
            </h2>
            <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
              Pick an illustrated avatar or upload your own photo. It appears across
              SplitX.
            </p>
          </div>
        </div>
        <span className="rounded-full bg-[var(--profile-surface-soft)] px-3 py-1 text-xs font-semibold text-[var(--profile-muted)]">
          {AVATAR_CATALOG.length} avatars
        </span>
      </div>

      <div className="mt-5 rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface-soft)] p-4">
        <div className="flex min-w-0 items-center gap-4">
          <UserAvatar
            avatar={pending}
            name={profile.fullName}
            size="xl"
            className="ring-4 ring-[var(--profile-surface)] shadow-lg shadow-slate-900/10"
          />
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[var(--profile-subtle)]">
              Profile preview
            </p>
            <p className="mt-1 truncate text-base font-bold text-[var(--profile-text)]">
              {profile.fullName}
            </p>
            <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1">
              <p className="text-xs text-[var(--profile-muted)]">
                {getAvatarLabel(pending)}
              </p>
              <span
                className={cn(
                  "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold",
                  isDirty
                    ? "bg-amber-500/15 text-amber-700"
                    : "bg-emerald-500/15 text-emerald-700",
                )}
              >
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    isDirty ? "bg-amber-500" : "bg-emerald-500",
                  )}
                  aria-hidden="true"
                />
                {isDirty ? "Unsaved selection" : "Current avatar"}
              </span>
            </div>
          </div>
        </div>

        {saveError && (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{saveError}</span>
          </div>
        )}
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <Button
          type="button"
          variant="primary"
          size="md"
          onClick={handleSave}
          disabled={!isDirty || saving || readingFile}
        >
          <Save className="h-4 w-4" aria-hidden="true" />
          {saving ? "Saving..." : "Save Avatar"}
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="md"
          onClick={openFilePicker}
          disabled={saving || readingFile}
        >
          <ImagePlus className="h-4 w-4" aria-hidden="true" />
          {readingFile ? "Reading image..." : "Upload photo"}
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="md"
          onClick={resetToDefault}
          disabled={(isDefaultPending && isDefaultSaved) || saving}
        >
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Reset to default
        </Button>
      </div>

      <div className="mt-5">
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-5">
          {AVATAR_CATALOG.map((option) => {
            const selected =
              pending.type === "preset" && pending.avatarId === option.id;
            return (
              <button
                key={option.id}
                type="button"
                onClick={() => selectPreset(option.id)}
                aria-label={`Select ${option.label} avatar`}
                aria-pressed={selected}
                className={cn(
                  "group flex flex-col items-center gap-1.5 rounded-2xl border p-2.5 transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500",
                  selected
                    ? "border-emerald-500 bg-emerald-500/10"
                    : "border-transparent hover:border-[var(--profile-border)] hover:bg-[var(--profile-surface-soft)]",
                )}
              >
                <span className="relative">
                  <UserAvatar
                    avatar={createPresetAvatar(option.id)}
                    size="lg"
                    className={cn(
                      "transition group-hover:scale-105",
                      selected &&
                        "ring-4 ring-emerald-500 ring-offset-2 ring-offset-[var(--profile-surface)]",
                    )}
                  />
                  {selected && (
                    <span className="absolute -bottom-0.5 -right-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-white ring-2 ring-[var(--profile-surface)]">
                      <Check className="h-3 w-3" strokeWidth={3} aria-hidden="true" />
                    </span>
                  )}
                </span>
                <span
                  className={cn(
                    "max-w-full truncate text-[11px] font-semibold",
                    selected ? "text-emerald-600" : "text-[var(--profile-muted)]",
                  )}
                >
                  {option.label}
                </span>
              </button>
            );
          })}

          <button
            type="button"
            onClick={openFilePicker}
            aria-label="Upload custom avatar"
            aria-pressed={pending.type === "custom"}
            className={cn(
              "group flex flex-col items-center gap-1.5 rounded-2xl border p-2.5 transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500",
              pending.type === "custom"
                ? "border-emerald-500 bg-emerald-500/10"
                : "border-transparent hover:border-[var(--profile-border)] hover:bg-[var(--profile-surface-soft)]",
            )}
          >
            <span className="relative">
              {pending.type === "custom" && pending.avatarUrl ? (
                <UserAvatar
                  avatar={pending}
                  size="lg"
                  className="ring-4 ring-emerald-500 ring-offset-2 ring-offset-[var(--profile-surface)]"
                />
              ) : (
                <span className="flex h-14 w-14 items-center justify-center rounded-full border-2 border-dashed border-[var(--profile-subtle)] bg-[var(--profile-surface-soft)] text-[var(--profile-muted)] transition group-hover:border-emerald-500 group-hover:text-emerald-600">
                  <Upload className="h-5 w-5" aria-hidden="true" />
                </span>
              )}
              {pending.type === "custom" && (
                <span className="absolute -bottom-0.5 -right-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-white ring-2 ring-[var(--profile-surface)]">
                  <Check className="h-3 w-3" strokeWidth={3} aria-hidden="true" />
                </span>
              )}
            </span>
            <span
              className={cn(
                "max-w-full truncate text-[11px] font-semibold",
                pending.type === "custom"
                  ? "text-emerald-600"
                  : "text-[var(--profile-muted)]",
              )}
            >
              Upload
            </span>
          </button>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          onChange={handleFileChange}
          aria-label="Upload custom avatar file"
          tabIndex={-1}
        />

        <p className="mt-3 text-xs text-[var(--profile-muted)]">
          PNG, JPG or WebP. Maximum 2 MB. Your photo is previewed before you save it.
        </p>

        {uploadError && (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{uploadError}</span>
          </div>
        )}
      </div>
    </section>
  );
}
