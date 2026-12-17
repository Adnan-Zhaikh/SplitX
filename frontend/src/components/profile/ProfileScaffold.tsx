"use client";

import { useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { EditProfileModal } from "./EditProfileModal";
import { ProfileHeader } from "./ProfileHeader";
import { ProfileNav } from "./ProfileNav";
import { ProfileShell } from "./ProfileShell";
import { ToastStack } from "./Toast";
import type { ProfileController } from "./useProfileData";

interface ProfileScaffoldProps {
  controller: ProfileController;
  children: (actions: { openEdit: () => void }) => ReactNode;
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

  return (
    <ProfileShell darkMode={controller.preferences.darkMode}>
      <div className="mx-auto w-full max-w-[1440px] px-4 pb-14 pt-6 sm:px-6 lg:px-8 lg:pt-8">
        <ProfileHeader
          profile={controller.profile}
          isPreview={controller.isPreview}
          onEdit={openEdit}
          onChooseAvatar={handleChooseAvatar}
        />
        <ProfileNav className="mt-5" />
        <div className="mt-6">{children({ openEdit })}</div>
      </div>

      <EditProfileModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        profile={controller.profile}
        onSave={controller.updateProfile}
        onNotify={controller.pushToast}
      />

      <ToastStack toasts={controller.toasts} onDismiss={controller.dismissToast} />
    </ProfileShell>
  );
}
