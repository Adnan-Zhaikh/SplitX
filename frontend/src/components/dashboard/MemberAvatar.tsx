export interface MemberAvatarProps {
  name: string;
  avatarUrl?: string | null;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const PALETTES = [
  "bg-pastel-mint text-brand-700",
  "bg-pastel-lavender text-violet-600",
  "bg-pastel-sky text-navy-700",
  "bg-pastel-peach text-orange-600",
] as const;

const SIZES = { sm: "h-8 w-8 text-xs", md: "h-10 w-10 text-sm", lg: "h-14 w-14 text-lg" } as const;

export function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const first = parts[0]?.[0] ?? "?";
  const last = parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? "") : "";
  return (first + last).toUpperCase();
}

export default function MemberAvatar({ name, avatarUrl, size = "md", className = "" }: MemberAvatarProps) {
  if (avatarUrl) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img src={avatarUrl} alt="" className={`${SIZES[size]} shrink-0 rounded-full object-cover ${className}`} />
    );
  }
  const hash = Array.from(name).reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
  return (
    <span
      aria-hidden="true"
      className={`${SIZES[size]} ${PALETTES[hash % PALETTES.length]} flex shrink-0 items-center justify-center rounded-full font-semibold ${className}`}
    >
      {initialsOf(name)}
    </span>
  );
}
