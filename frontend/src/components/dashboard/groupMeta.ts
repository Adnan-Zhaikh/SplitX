import { Briefcase, Home, Plane, Tag, Users, type LucideIcon } from "lucide-react";
import type { GroupType } from "./types";

export interface GroupTypeMeta {
  value: GroupType;
  label: string;
  icon: LucideIcon;
  /** Pastel tile classes (background + icon color). */
  tint: string;
}

export const GROUP_TYPES: readonly GroupTypeMeta[] = [
  { value: "trip", label: "Trip", icon: Plane, tint: "bg-pastel-sky text-navy-700" },
  { value: "home", label: "Home", icon: Home, tint: "bg-pastel-mint text-brand-700" },
  { value: "friends", label: "Friends", icon: Users, tint: "bg-pastel-lavender text-violet-600" },
  { value: "work", label: "Work", icon: Briefcase, tint: "bg-pastel-peach text-orange-600" },
  { value: "other", label: "Other", icon: Tag, tint: "bg-slate-100 text-slate-600" },
];

export function getGroupMeta(type: GroupType): GroupTypeMeta {
  return GROUP_TYPES.find((meta) => meta.value === type) ?? GROUP_TYPES[GROUP_TYPES.length - 1];
}
