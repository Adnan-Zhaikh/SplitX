"use client";

import { ProfileScaffold } from "@/components/profile/ProfileScaffold";
import { Settings } from "@/components/profile/Settings";
import { useProfileData } from "@/components/profile/useProfileData";

export default function ProfileSettingsPage() {
  const controller = useProfileData();

  return (
    <ProfileScaffold controller={controller}>
      {() => (
        <div className="mx-auto max-w-4xl">
          <Settings
            preferences={controller.preferences}
            syncState={controller.preferencesSync}
            onChange={controller.updatePreferences}
          />
        </div>
      )}
    </ProfileScaffold>
  );
}
