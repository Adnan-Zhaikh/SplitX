"use client";

import { useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import Loader from "@/components/common/Loader";
import { EditProfileModal } from "./EditProfileModal";
import { ProfileHeader } from "./ProfileHeader";
import { ProfileNav } from "./ProfileNav";
import { ProfileShell } from "./ProfileShell";
import { ToastStack } from "./Toast";
import type { UserProfile } from "./types";
import type { ProfileController } from "./useProfileData";

interface ProfileScaffoldProps {
  controller: ProfileController;
  children: (actions: { openEdit: () => void; profile: UserProfile }) => ReactNode;
}

/**
 * Shared chrome for /profile, /profile/settings and /profile/privacy-security.
 * It renders the profile header, subsection navigation, edit modal and toasts.
 */
export function ProfileScaffold({ controller, children }: ProfileScaffoldProps) {
  const [editOpen, setEditOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();

  const openEdit = () => setEditOpen(true);
  const { profile } = controller;

  const handleChooseAvatar = () => {
    const path = pathname ? pathname.replace(/\/+$/, "") : "";
    if (path === "/profile") {
      document
        .getElementById("avatar-gallery")
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    router.push("/profile#avatar-gallery");
  };

  if (!profile) {
    return (
      <div className="flex justify-center py-24">
        <Loader size="lg" label="Loading your profile" />
      </div>
    );
  }

  return (
    <ProfileShell darkMode={controller.preferences.darkMode}>
      <div className="mx-auto w-full max-w-[1440px] px-4 pb-14 pt-6 sm:px-6 lg:px-8 lg:pt-8">
        <ProfileHeader
          profile={profile}
          onEdit={openEdit}
          onChooseAvatar={handleChooseAvatar}
        />
        <ProfileNav className="mt-5" />
        <div className="mt-6">{children({ openEdit, profile })}</div>
      </div>

      <EditProfileModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        profile={profile}
        onSave={controller.updateProfile}
        onNotify={controller.pushToast}
      />

      <ToastStack toasts={controller.toasts} onDismiss={controller.dismissToast} />
    </ProfileShell>
  );
}
