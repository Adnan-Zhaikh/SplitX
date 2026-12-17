"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, Save, X } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import { ProfileModal } from "./ProfileModal";
import { UserAvatar } from "./UserAvatar";
import type { Sourced, ToastTone, UpdateProfileInput, UserProfile } from "./types";
import { isValidEmail, isValidPhone } from "./utils";

interface EditProfileModalProps {
  open: boolean;
  onClose: () => void;
  profile: UserProfile;
  onSave: (input: UpdateProfileInput) => Promise<Sourced<UserProfile>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
}

interface FieldErrors {
  fullName?: string;
  email?: string;
  phone?: string;
}

export function EditProfileModal({
  open,
  onClose,
  profile,
  onSave,
  onNotify,
}: EditProfileModalProps) {
  const [fullName, setFullName] = useState(profile.fullName);
  const [email, setEmail] = useState(profile.email);
  const [phone, setPhone] = useState(profile.phone);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setFullName(profile.fullName);
    setEmail(profile.email);
    setPhone(profile.phone);
    setErrors({});
    setFormError("");
    setSaving(false);
  }, [open, profile]);

  const validate = (): FieldErrors => {
    const nextErrors: FieldErrors = {};
    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();
    const trimmedPhone = phone.trim();

    if (!trimmedName) {
      nextErrors.fullName = "Full name is required.";
    } else if (trimmedName.length < 2) {
      nextErrors.fullName = "Full name must be at least 2 characters.";
    } else if (trimmedName.length > 60) {
      nextErrors.fullName = "Full name must be 60 characters or fewer.";
    }

    if (!trimmedEmail) {
      nextErrors.email = "Email address is required.";
    } else if (!isValidEmail(trimmedEmail)) {
      nextErrors.email = "Enter a valid email address, like name@example.com.";
    }

    if (trimmedPhone && !isValidPhone(trimmedPhone)) {
      nextErrors.phone = "Enter a valid phone number with 10 to 15 digits.";
    }

    return nextErrors;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;

    const nextErrors = validate();
    setErrors(nextErrors);
    setFormError("");
    if (Object.keys(nextErrors).length > 0) return;

    setSaving(true);
    try {
      const result = await onSave({
        fullName: fullName.trim(),
        email: email.trim(),
        phone: phone.trim(),
      });
      onNotify?.(
        result.source === "api"
          ? "Profile updated."
          : "Profile updated on this device in preview mode. Backend sync is pending.",
        result.source === "api" ? "success" : "info",
      );
      onClose();
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not save your profile right now. Nothing was changed.");
    } finally {
      setSaving(false);
    }
  };

  const handleClose = () => {
    if (saving) return;
    onClose();
  };

  return (
    <ProfileModal open={open} onClose={handleClose} title="Edit Profile" size="md">
      <form onSubmit={handleSubmit} noValidate className="space-y-5 text-slate-900">
        <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-3">
          <UserAvatar avatar={profile.avatar} name={fullName || profile.fullName} size="lg" />
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">
              {fullName.trim() || profile.fullName}
            </p>
            <p className="mt-0.5 text-xs text-slate-500">
              Change your photo in the avatar gallery on the Profile page.
            </p>
          </div>
        </div>

        {formError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{formError}</span>
          </div>
        )}

        <Input
          id="profile-full-name"
          label="Full name"
          type="text"
          value={fullName}
          onChange={(event) => setFullName(event.target.value)}
          placeholder="Your full name"
          autoComplete="name"
          maxLength={60}
          disabled={saving}
          error={errors.fullName}
        />

        <Input
          id="profile-email"
          label="Email address"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="name@example.com"
          autoComplete="email"
          disabled={saving}
          error={errors.email}
        />

        <div>
          <Input
            id="profile-phone"
            label="Phone number"
            type="tel"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            placeholder="+91 98765 43210"
            autoComplete="tel"
            inputMode="tel"
            maxLength={20}
            disabled={saving}
            error={errors.phone}
          />
          <p className="mt-1.5 text-xs text-slate-500">
            Optional. Use 10 to 15 digits, with an optional country code.
          </p>
        </div>

        <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={handleClose}
            disabled={saving}
          >
            <X className="h-4 w-4" aria-hidden="true" />
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="md" disabled={saving}>
            <Save className="h-4 w-4" aria-hidden="true" />
            {saving ? "Saving..." : "Save Profile"}
          </Button>
        </div>
      </form>
    </ProfileModal>
  );
}
