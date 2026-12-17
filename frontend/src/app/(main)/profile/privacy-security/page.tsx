"use client";

import { PrivacySecurity } from "@/components/profile/PrivacySecurity";
import { ProfileScaffold } from "@/components/profile/ProfileScaffold";
import { useProfileData } from "@/components/profile/useProfileData";

export default function ProfilePrivacySecurityPage() {
  const controller = useProfileData();

  return (
    <ProfileScaffold controller={controller}>
      {() => (
        <div className="mx-auto max-w-4xl">
          <PrivacySecurity
            onChangePassword={controller.changePassword}
            onLogout={controller.logout}
            onDeleteAccount={controller.deleteAccount}
            onNotify={controller.pushToast}
          />
        </div>
      )}
    </ProfileScaffold>
  );
}
