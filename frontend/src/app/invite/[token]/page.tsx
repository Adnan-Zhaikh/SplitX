"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2, MailWarning, Users } from "lucide-react";
import Button from "@/components/common/Button";
import Loader from "@/components/common/Loader";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/lib/api";
import { acceptInvitation, previewInvitation } from "@/lib/invitations";
import { loginUrlWithNext, registerUrlWithNext } from "@/lib/redirect";
import type { InvitationPreview } from "@/types/group";

const STATUS_MESSAGES: Record<InvitationPreview["status"], string> = {
  pending: "",
  accepted: "This invitation has already been used.",
  expired: "This invitation has expired. Ask the group admin for a new one.",
  cancelled: "This invitation was cancelled. Ask the group admin for a new one.",
};

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-100 bg-white p-8 text-center shadow-card">{children}</div>
    </main>
  );
}

export default function InvitePage() {
  const params = useParams<{ token: string }>();
  const token = Array.isArray(params.token) ? params.token[0] : params.token;
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [joining, setJoining] = useState(false);
  const [joinedName, setJoinedName] = useState<string | null>(null);

  useEffect(() => {
    if (isLoading || !isAuthenticated || !token) return;
    let cancelled = false;
    previewInvitation(token)
      .then((result) => {
        if (!cancelled) setPreview(result);
      })
      .catch((previewError) => {
        if (!cancelled) {
          setError(
            previewError instanceof ApiError && previewError.status === 404
              ? "This invitation link isn't valid. Check that you copied the whole link."
              : previewError instanceof Error
                ? previewError.message
                : "Couldn't load this invitation.",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [isLoading, isAuthenticated, token]);

  async function handleJoin() {
    setJoining(true);
    setError(null);
    try {
      const group = await acceptInvitation(token);
      setJoinedName(group.name);
    } catch (joinError) {
      setError(joinError instanceof Error ? joinError.message : "Couldn't join the group. Try again.");
    } finally {
      setJoining(false);
    }
  }

  if (isLoading) {
    return (
      <Shell>
        <Loader label="Checking your session" />
      </Shell>
    );
  }

  const here = `/invite/${token}`;

  if (!isAuthenticated) {
    return (
      <Shell>
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-brand-50 text-brand-600">
          <Users className="h-7 w-7" aria-hidden="true" />
        </span>
        <h1 className="mt-5 text-xl font-bold text-navy-900">You&apos;ve been invited to a group</h1>
        <p className="mt-2 text-sm text-slate-500">Log in or create a free SplitX account to see the group and join it.</p>
        <div className="mt-6 flex flex-col gap-3">
          <Link
            href={loginUrlWithNext(here)}
            className="inline-flex h-11 items-center justify-center rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Log in
          </Link>
          <Link
            href={registerUrlWithNext(here)}
            className="inline-flex h-11 items-center justify-center rounded-xl border border-slate-200 px-4 text-sm font-semibold text-navy-900 hover:bg-slate-50"
          >
            Create account
          </Link>
        </div>
      </Shell>
    );
  }

  if (joinedName) {
    return (
      <Shell>
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-brand-50 text-brand-600">
          <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
        </span>
        <h1 className="mt-5 text-xl font-bold text-navy-900">You joined {joinedName}</h1>
        <p className="mt-2 text-sm text-slate-500">You can now see its expenses and add your own.</p>
        <Button className="mt-6 w-full" onClick={() => router.replace("/dashboard")}>
          Go to dashboard
        </Button>
      </Shell>
    );
  }

  if (error && !preview) {
    return (
      <Shell>
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-rose-50 text-rose-600">
          <MailWarning className="h-7 w-7" aria-hidden="true" />
        </span>
        <p role="alert" className="mt-5 text-sm text-slate-600">
          {error}
        </p>
        <Button className="mt-6 w-full" variant="secondary" onClick={() => router.replace("/dashboard")}>
          Go to dashboard
        </Button>
      </Shell>
    );
  }

  if (!preview) {
    return (
      <Shell>
        <Loader label="Loading invitation" />
      </Shell>
    );
  }

  const unavailable = preview.status !== "pending" ? STATUS_MESSAGES[preview.status] : "";
  // For a pending invitation, `canAccept` is false when it is for another email address
  // (only email-restricted invitations have one) or when you are already in the group.
  const wrongEmail =
    preview.status === "pending" && !preview.canAccept
      ? preview.isEmailRestricted
        ? "This invitation may have been sent to a different email address. If you're already in the group, you don't need to join again. Otherwise log in with the invited account."
        : "You're already a member of this group."
      : "";

  return (
    <Shell>
      <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-brand-50 text-brand-600">
        <Users className="h-7 w-7" aria-hidden="true" />
      </span>
      <p className="mt-5 text-sm text-slate-500">{preview.inviterName} invited you to join</p>
      <h1 className="mt-1 text-2xl font-bold text-navy-900">{preview.groupName}</h1>
      {preview.groupDescription && <p className="mt-2 text-sm text-slate-500">{preview.groupDescription}</p>}
      <p className="mt-3 text-sm text-slate-500">
        {preview.memberCount} {preview.memberCount === 1 ? "member" : "members"} · {preview.currency}
      </p>

      {(unavailable || wrongEmail) && (
        <p role="alert" className="mt-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {unavailable || wrongEmail}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </p>
      )}

      <div className="mt-6 flex flex-col gap-3">
        <Button onClick={handleJoin} loading={joining} disabled={!preview.canAccept || preview.status !== "pending"}>
          Join group
        </Button>
        <Button variant="secondary" onClick={() => router.replace("/dashboard")} disabled={joining}>
          Not now
        </Button>
      </div>
    </Shell>
  );
}
