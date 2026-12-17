"use client";

import { AboutSplitX } from "@/components/profile/AboutSplitX";
import { AccountDetails } from "@/components/profile/AccountDetails";
import { AvatarGallery } from "@/components/profile/AvatarGallery";
import { ProfileScaffold } from "@/components/profile/ProfileScaffold";
import { useProfileData } from "@/components/profile/useProfileData";

export default function ProfilePage() {
  const controller = useProfileData();

  return (
    <ProfileScaffold controller={controller}>
      {({ openEdit }) => (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          <div className="xl:col-span-7">
            <AvatarGallery
              profile={controller.profile}
              onSave={controller.saveAvatar}
              onNotify={controller.pushToast}
            />
          </div>
          <div className="flex flex-col gap-6 xl:col-span-5">
            <AccountDetails profile={controller.profile} onEdit={openEdit} />
            <AboutSplitX />
          </div>
        </div>
      )}
    </ProfileScaffold>
  );
}
