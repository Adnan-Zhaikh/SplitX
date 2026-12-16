import { Loader2 } from "lucide-react";

export interface LoaderProps {
  size?: "sm" | "md" | "lg";
  /** Visible text next to the spinner. Hidden from sight (but announced) when omitted. */
  label?: string;
  /** Centers the loader over the whole viewport. */
  fullScreen?: boolean;
  /** "inherit" uses the surrounding text color, e.g. inside a button. */
  tone?: "brand" | "inherit";
  className?: string;
}

const sizes = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-10 w-10" } as const;

export default function Loader({
  size = "md",
  label,
  fullScreen = false,
  tone = "brand",
  className = "",
}: LoaderProps) {
  const toneClass = tone === "brand" ? "text-brand-600" : "";
  const layout = fullScreen
    ? "fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 bg-white"
    : "inline-flex items-center justify-center gap-3";

  return (
    <div
      role="status"
      aria-live="polite"
      className={`${layout} ${toneClass} ${className}`}
    >
      <Loader2 className={`${sizes[size]} animate-spin`} aria-hidden="true" />
      <span className={label ? "text-sm font-medium text-slate-600" : "sr-only"}>{label ?? "Loading"}</span>
    </div>
  );
}
