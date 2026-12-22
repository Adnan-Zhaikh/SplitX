import type { ReactNode } from "react";

/** Profile page backdrop. Theme colours come from globals.css. */
export function ProfileShell({ children }: { children: ReactNode }) {
  return (
    <div className="-mx-4 -mt-6 -mb-24 min-h-full pb-24 lg:-mx-8 lg:-mb-8 lg:pb-8 bg-[var(--profile-bg)] text-[var(--profile-text)] transition-colors duration-200">
      {children}
    </div>
  );
}
