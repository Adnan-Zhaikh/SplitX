"use client";

import { useState, type FormEvent } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  LockKeyhole,
  X,
} from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import type {
  ChangePasswordInput,
  PasswordChangeResult,
  Sourced,
  ToastTone,
} from "./types";
import {
  cn,
  getPasswordChecks,
  getPasswordScore,
  getPasswordStrengthLabel,
} from "./utils";

interface ChangePasswordProps {
  onChangePassword: (
    input: ChangePasswordInput,
  ) => Promise<Sourced<PasswordChangeResult>>;
  onNotify?: (message: string, tone?: ToastTone) => void;
  className?: string;
}

interface PasswordErrors {
  current?: string;
  next?: string;
  confirm?: string;
}

interface PasswordFieldProps {
  id: string;
  label: string;
  value: string;
  visible: boolean;
  autoComplete: string;
  placeholder: string;
  disabled: boolean;
  error?: string;
  onChange: (value: string) => void;
  onToggleVisible: () => void;
}

function PasswordField({
  id,
  label,
  value,
  visible,
  autoComplete,
  placeholder,
  disabled,
  error,
  onChange,
  onToggleVisible,
}: PasswordFieldProps) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <label
          htmlFor={id}
          className="text-sm font-semibold text-[var(--profile-text)]"
        >
          {label}
        </label>
        <button
          type="button"
          onClick={onToggleVisible}
          aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          aria-pressed={visible}
          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-[var(--profile-muted)] transition hover:bg-[var(--profile-surface-soft)] hover:text-[var(--profile-text)] focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
        >
          {visible ? (
            <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {visible ? "Hide" : "Show"}
        </button>
      </div>
      <Input
        id={id}
        type={visible ? "text" : "password"}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        disabled={disabled}
        error={error}
      />
    </div>
  );
}

export function ChangePassword({
  onChangePassword,
  onNotify,
  className,
}: ChangePasswordProps) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState<PasswordErrors>({});
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const checks = getPasswordChecks(newPassword);
  const score = getPasswordScore(newPassword);
  const strengthLabel = getPasswordStrengthLabel(score);
  const strengthColor =
    score <= 2 ? "bg-rose-500" : score === 3 ? "bg-amber-500" : score === 4 ? "bg-sky-500" : "bg-emerald-500";
  const strengthTextColor =
    score <= 2 ? "text-rose-600" : score === 3 ? "text-amber-600" : score === 4 ? "text-sky-600" : "text-emerald-600";

  const validate = (): PasswordErrors => {
    const nextErrors: PasswordErrors = {};

    if (!currentPassword) {
      nextErrors.current = "Enter your current password.";
    }

    if (!newPassword) {
      nextErrors.next = "Enter a new password.";
    } else if (checks.some((check) => !check.passed)) {
      nextErrors.next = "Your new password must meet all the requirements below.";
    } else if (newPassword === currentPassword) {
      nextErrors.next = "New password must be different from your current password.";
    }

    if (!confirmPassword) {
      nextErrors.confirm = "Confirm your new password.";
    } else if (confirmPassword !== newPassword) {
      nextErrors.confirm = "Passwords do not match.";
    }

    return nextErrors;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;

    const nextErrors = validate();
    setErrors(nextErrors);
    setFormError("");
    setSuccessMessage("");
    if (Object.keys(nextErrors).length > 0) return;

    setSubmitting(true);
    try {
      const result = await onChangePassword({
        currentPassword,
        newPassword,
      });

      if (result.source === "api" && result.data.changed) {
        setCurrentPassword("");
        setNewPassword("");
        setConfirmPassword("");
        setShowCurrent(false);
        setShowNew(false);
        setShowConfirm(false);
        setSuccessMessage(
          "Password changed. Use your new password the next time you log in.",
        );
        onNotify?.("Password updated.", "success");
      } else {
        setFormError(
          "Password was not changed. The backend is unavailable, and passwords are never stored in the browser.",
        );
      }
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Could not change your password right now. Nothing was changed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      className={cn(
        "rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6",
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
          <KeyRound className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-lg font-bold tracking-tight text-[var(--profile-text)]">
            Change Password
          </h2>
          <p className="mt-0.5 text-sm text-[var(--profile-muted)]">
            Use a strong password that you do not use on other sites.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-4">
        {formError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{formError}</span>
          </div>
        )}

        {successMessage && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-700"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{successMessage}</span>
          </div>
        )}

        <PasswordField
          id="current-password"
          label="Current password"
          value={currentPassword}
          visible={showCurrent}
          autoComplete="current-password"
          placeholder="Enter your current password"
          disabled={submitting}
          error={errors.current}
          onChange={setCurrentPassword}
          onToggleVisible={() => setShowCurrent((value) => !value)}
        />

        <PasswordField
          id="new-password"
          label="New password"
          value={newPassword}
          visible={showNew}
          autoComplete="new-password"
          placeholder="Create a strong password"
          disabled={submitting}
          error={errors.next}
          onChange={setNewPassword}
          onToggleVisible={() => setShowNew((value) => !value)}
        />

        {newPassword.length > 0 && (
          <div className="rounded-2xl border border-[var(--profile-border)] bg-[var(--profile-surface-soft)] p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[var(--profile-muted)]">
                Password strength
              </span>
              <span className={cn("text-xs font-bold", strengthTextColor)}>
                {strengthLabel}
              </span>
            </div>
            <div className="mt-2 flex gap-1.5" aria-hidden="true">
              {[0, 1, 2, 3, 4].map((index) => (
                <span
                  key={index}
                  className={cn(
                    "h-1.5 flex-1 rounded-full transition-colors",
                    index < score ? strengthColor : "bg-[var(--profile-border)]",
                  )}
                />
              ))}
            </div>
            <ul className="mt-3 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
              {checks.map((check) => (
                <li
                  key={check.id}
                  className={cn(
                    "flex items-center gap-1.5 text-xs",
                    check.passed
                      ? "text-emerald-600"
                      : "text-[var(--profile-muted)]",
                  )}
                >
                  {check.passed ? (
                    <Check className="h-3.5 w-3.5 shrink-0" strokeWidth={3} aria-hidden="true" />
                  ) : (
                    <X className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  )}
                  <span>{check.label}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <PasswordField
          id="confirm-password"
          label="Confirm password"
          value={confirmPassword}
          visible={showConfirm}
          autoComplete="new-password"
          placeholder="Re-enter your new password"
          disabled={submitting}
          error={errors.confirm}
          onChange={setConfirmPassword}
          onToggleVisible={() => setShowConfirm((value) => !value)}
        />

        <div className="flex flex-col gap-3 border-t border-[var(--profile-border)] pt-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-start gap-1.5 text-xs leading-5 text-[var(--profile-muted)]">
            <LockKeyhole className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Passwords are sent only to the backend. They are never saved in this
            browser.
          </p>
          <Button
            type="submit"
            variant="primary"
            size="md"
            disabled={submitting}
            className="shrink-0"
          >
            <LockKeyhole className="h-4 w-4" aria-hidden="true" />
            {submitting ? "Saving..." : "Save password"}
          </Button>
        </div>
      </form>
    </section>
  );
}
