import Link from "next/link";
import { BrandMark } from "@/components/common/Sidebar";

export default function Footer() {
  return (
    <footer className="border-t border-slate-200/70">
      <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-5 px-5 py-8 sm:flex-row sm:px-8">
        <BrandMark href="/" />
        <nav aria-label="Footer" className="flex items-center gap-6 text-sm font-semibold text-slate-500">
          <Link href="/login" className="hover:text-navy-900">
            Log in
          </Link>
          <Link href="/register" className="hover:text-navy-900">
            Create account
          </Link>
        </nav>
        <p className="text-sm text-slate-500">© {new Date().getFullYear()} SplitX. All rights reserved.</p>
      </div>
    </footer>
  );
}
