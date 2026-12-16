export interface Profile {
  id: string;
  name: string;
  email: string;
  phone?: string;
  avatarUrl?: string | null;
  joinedAt?: string;
}

export interface UpdateProfilePayload {
  name?: string;
  email?: string;
  phone?: string;
}

export interface ChangePasswordPayload {
  currentPassword: string;
  newPassword: string;
}

export interface UserSettings {
  currency: string;
  pushNotifications: boolean;
  emailNotifications: boolean;
}

export interface PrivacySettings {
  profileVisibleToGroupMembers: boolean;
  twoFactorEnabled: boolean;
}
