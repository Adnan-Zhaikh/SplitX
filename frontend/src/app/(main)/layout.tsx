"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import BottomNav from "@/components/common/BottomNav";
import Loader from "@/components/common/Loader";
import Navbar from "@/components/common/Navbar";
import Sidebar from "@/components/common/Sidebar";
import { useAuth } from "@/hooks/useAuth";

/** Dashboard shell shared by Dashboard, Settlement and Profile. Redirects to /login when signed out. */
export default function MainLayout({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) router.replace("/login");
  }, [isAuthenticated, isLoading, router]);

  if (isLoading || !isAuthenticated) return <Loader fullScreen label="Loading your workspace" />;

  return (
    <div className="min-h-screen bg-white">
      <Sidebar />
      <div className="flex min-h-screen flex-col lg:pl-64">
        <Navbar />
        <main className="flex-1 px-4 py-6 pb-24 lg:px-8 lg:pb-8">{children}</main>
      </div>
      <BottomNav />
    </div>
  );
}
