import { BrandMark } from "@/components/common/Sidebar";
import AuthLinks from "./AuthLinks";

const LINKS = [
  { label: "Features", href: "#features" },
  { label: "How it works", href: "#how-it-works" },
];

export default function LandingNav() {
  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <BrandMark href="/" />

        <nav aria-label="Page sections" className="hidden items-center gap-8 md:flex">
          {LINKS.map(({ label, href }) => (
            <a
              key={href}
              href={href}
              className="text-sm font-semibold text-slate-600 transition-colors hover:text-navy-900"
            >
              {label}
            </a>
          ))}
        </nav>

        <AuthLinks variant="nav" />
      </div>
    </header>
  );
}
