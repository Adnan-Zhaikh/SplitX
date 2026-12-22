"use client";

import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  LogOut,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import { ChangePassword } from "./ChangePassword";
import { ProfileModal } from "./ProfileModal";
import type { ChangePasswordInput, ToastTone } from "./types";
import { cn } from "./utils";

interface PrivacySecurityProps {
  onChangePassword: (input: ChangePasswordInput) => Promise<void>;
  onLogout: () => Promise<void>;
  /** Requires the current password. Resolves after the account is deleted. */
  onDeleteAccount: (password: string) => Promise<void>;
  onNotify?: (message: string, tone?: ToastTone) => void;
  className?: string;
}

export function PrivacySecurity({
  onChangePassword,
  onLogout,
  onDeleteAccount,
  onNotify,
  className,
}: PrivacySecurityProps) {
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");
  const [deleteConfirmText, setDeleteConfirmText] = useState("");
  const [deletePassword, setDeletePassword] = useState("");

  const openLogout = () => {
    setLogoutError("");
    setLogoutOpen(true);
  };

  const closeLogout = () => {
    if (loggingOut) return;
    setLogoutOpen(false);
    setLogoutError("");
  };

  const handleLogout = async () => {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError("");
    try {
      await onLogout();
      setLogoutOpen(false);
    } catch (error) {
      setLogoutError(
        error instanceof Error
          ? error.message
          : "Could not log out right now. Nothing changed.",
      );
    } finally {
      setLoggingOut(false);
    }
  };

  const openDelete = () => {
    setDeleteConfirmText("");
    setDeletePassword("");
    setDeleteError("");
    setDeleteOpen(true);
  };

  const closeDelete = () => {
    if (deleting) return;
    setDeleteOpen(false);
    setDeleteConfirmText("");
    setDeletePassword("");
    setDeleteError("");
  };

  const handleDelete = async () => {
    if (deleting || deleteConfirmText.trim() !== "DELETE" || !deletePassword) return;
    setDeleting(true);
    setDeleteError("");
    try {
      // On success the app signs you out and goes to the login page.
      await onDeleteAccount(deletePassword);
      setDeleteOpen(false);
    } catch (error) {
      setDeleteError(
        error instanceof Error ? error.message : "Could not delete your account right now. Nothing was deleted.",
      );
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className={cn("space-y-6", className)}>
      <div className="flex items-start gap-3">
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600">
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-xl font-bold tracking-tight text-[var(--profile-text)] sm:text-2xl">
            Privacy &amp; Security
          </h2>
          <p className="mt-1 text-sm text-[var(--profile-muted)]">
            Manage your password, sessions and account access.
          </p>
        </div>
      </div>

      <ChangePassword onChangePassword={onChangePassword} onNotify={onNotify} />

      <section className="rounded-[26px] border border-[var(--profile-border)] bg-[var(--profile-surface)] p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-sky-500/10 text-sky-600">
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h3 className="text-base font-bold text-[var(--profile-text)]">
                Log out
              </h3>
              <p className="mt-0.5 max-w-xl text-sm text-[var(--profile-muted)]">
                Sign out of SplitX on this device. You will need to log in again to
                see your groups and balances.
              </p>
            </div>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={openLogout}
            className="shrink-0"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            Log out
          </Button>
        </div>
      </section>

      <section className="rounded-[26px] border border-rose-200 bg-rose-50/60 p-5 shadow-[0_14px_40px_-24px_rgba(15,23,42,0.2)] sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-rose-100 text-rose-600">
              <Trash2 className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h3 className="text-base font-bold text-slate-900">Delete account</h3>
              <p className="mt-0.5 max-w-xl text-sm text-slate-600">
                Permanently delete your SplitX account and personal data. This action
                cannot be undone.
              </p>
            </div>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={openDelete}
            className="shrink-0 border-rose-200 bg-white text-rose-600 hover:bg-rose-50 hover:text-rose-700"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Delete account
          </Button>
        </div>
      </section>

      <ProfileModal
        open={logoutOpen}
        onClose={closeLogout}
        title="Log out of SplitX?"
        size="md"
      >
        <div className="space-y-4 text-slate-900">
          <div className="flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-sky-100 text-sky-600">
              <LogOut className="h-5 w-5" aria-hidden="true" />
            </span>
            <p className="text-sm leading-6 text-slate-600">
              You will be signed out on this device. Your groups, balances and saved
              profile stay safe for your next login.
            </p>
          </div>

          {logoutError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{logoutError}</span>
            </div>
          )}

          <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={closeLogout}
              disabled={loggingOut}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="primary"
              size="md"
              onClick={handleLogout}
              disabled={loggingOut}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              {loggingOut ? "Logging out..." : "Log out"}
            </Button>
          </div>
        </div>
      </ProfileModal>

      <ProfileModal
        open={deleteOpen}
        onClose={closeDelete}
        title="Delete Account"
        size="md"
      >
        <div className="space-y-4 text-slate-900">
          <div className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-100 text-rose-600">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="text-sm leading-6 text-slate-700">
              <p className="font-semibold text-slate-900">
                This action cannot be undone.
              </p>
              <p className="mt-1">
                Your name, email, phone and picture are erased and you are removed
                from your groups. Expenses you shared stay in those groups for the
                other members, under &quot;Deleted user&quot;. You can&apos;t delete your
                account while you have an unsettled balance.
              </p>
            </div>
          </div>

          {deleteError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{deleteError}</span>
            </div>
          )}

          <div>
            <Input
              id="delete-account-confirmation"
              label="Type DELETE to confirm"
              type="text"
              value={deleteConfirmText}
              onChange={(event) => setDeleteConfirmText(event.target.value)}
              placeholder="DELETE"
              autoComplete="off"
              disabled={deleting}
            />
            <p className="mt-1.5 text-xs text-slate-500">
              This confirmation helps prevent accidental deletion.
            </p>
          </div>

          <Input
            id="delete-account-password"
            label="Your password"
            type="password"
            value={deletePassword}
            onChange={(event) => setDeletePassword(event.target.value)}
            autoComplete="current-password"
            disabled={deleting}
          />

          <div className="flex flex-col-reverse gap-2 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={closeDelete}
              disabled={deleting}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={handleDelete}
              disabled={deleting || deleteConfirmText.trim() !== "DELETE" || !deletePassword}
              style={{ backgroundColor: "#E11D48", color: "#FFFFFF", borderColor: "#E11D48" }}
              className="hover:opacity-90 disabled:opacity-50"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              {deleting ? "Deleting..." : "Delete account"}
            </Button>
          </div>
        </div>
      </ProfileModal>
    </div>
  );
}
