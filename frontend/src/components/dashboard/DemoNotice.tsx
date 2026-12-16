import { Info } from "lucide-react";
import type { ReactNode } from "react";

/** Tells people when something is sample data or a local-only action, so nothing looks saved when it isn't. */
export default function DemoNotice({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div role="note" className={`flex gap-3 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-800 ${className}`}>
      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <p>{children}</p>
    </div>
  );
}
