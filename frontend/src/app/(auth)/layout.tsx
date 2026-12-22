"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { HandCoins, ScanLine, Users, type LucideIcon } from "lucide-react";
import Loader from "@/components/common/Loader";
import { BrandMark } from "@/components/common/Sidebar";
import { useAuth } from "@/hooks/useAuth";
import { getPostLoginRedirect } from "@/lib/redirect";

const HIGHLIGHTS: { icon: LucideIcon; text: string; tint: string }[] = [
  { icon: ScanLine, text: "Scan a receipt and assign each item.", tint: "bg-pastel-mint text-brand-700" },
  { icon: Users, text: "Create groups and invite friends with a QR code.", tint: "bg-pastel-lavender text-violet-600" },
  { icon: HandCoins, text: "See who owes what and settle up.", tint: "bg-pastel-sky text-navy-700" },
];

/** Shared two-panel shell for login and registration. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && isAuthenticated) router.replace(getPostLoginRedirect());
  }, [isAuthenticated, isLoading, router]);

  if (isLoading || isAuthenticated) return <Loader fullScreen label="Loading" />;

  return (
    <div className="grid min-h-screen lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="hidden flex-col justify-between bg-navy-900 p-12 text-white lg:flex">
        <BrandMark href="/" className="[&_span]:text-white" />
        <div>
          <h2 className="max-w-md text-4xl font-bold leading-tight">Split bills without the awkward math.</h2>
          <ul className="mt-10 space-y-4">
            {HIGHLIGHTS.map(({ icon: Icon, text, tint }) => (
              <li key={text} className="flex items-center gap-4 rounded-2xl bg-white/5 p-4">
                <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${tint}`}>
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="text-sm font-medium text-white/90">{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-sm text-white/50">Fair splits for trips, flats and nights out.</p>
      </aside>

      <main className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md">
          <BrandMark href="/" className="mb-8 lg:hidden" />
          {children}
        </div>
      </main>
    </div>
  );
}
