"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import Loader from "@/components/common/Loader";
import { useAuth } from "@/hooks/useAuth";

/** Entry point: sends people to the dashboard or the login page. */
export default function HomePage() {
  const { isAuthenticated, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isLoading) return;
    router.replace(isAuthenticated ? "/dashboard" : "/login");
  }, [isAuthenticated, isLoading, router]);

  return <Loader fullScreen label="Opening SplitX" />;
}
