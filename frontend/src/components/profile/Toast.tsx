"use client";

import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import type { ToastMessage, ToastTone } from "./types";
import { cn } from "./utils";

interface ToastStackProps {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

const TONE_STYLES: Record<ToastTone, { container: string; icon: string }> = {
  success: {
    container: "border-emerald-200 bg-white text-slate-900",
    icon: "text-emerald-600",
  },
  error: {
    container: "border-rose-200 bg-white text-slate-900",
    icon: "text-rose-600",
  },
  info: {
    container: "border-sky-200 bg-white text-slate-900",
    icon: "text-sky-600",
  },
};

function ToneIcon({ tone }: { tone: ToastTone }) {
  if (tone === "success") return <CheckCircle2 className="h-5 w-5" aria-hidden="true" />;
  if (tone === "error") return <AlertCircle className="h-5 w-5" aria-hidden="true" />;
  return <Info className="h-5 w-5" aria-hidden="true" />;
}

export function ToastStack({ toasts, onDismiss }: ToastStackProps) {
  if (toasts.length === 0) return null;

  return (
    <div
      className="pointer-events-none fixed bottom-5 right-4 z-[100] flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2 sm:right-6"
      aria-live="polite"
    >
      {toasts.map((toast) => {
        const styles = TONE_STYLES[toast.tone];
        return (
          <div
            key={toast.id}
            role="status"
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-2xl border px-4 py-3 shadow-xl shadow-slate-900/10",
              styles.container,
            )}
          >
            <span className={cn("mt-0.5 shrink-0", styles.icon)}>
              <ToneIcon tone={toast.tone} />
            </span>
            <p className="flex-1 text-sm font-medium leading-5">{toast.message}</p>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Dismiss notification"
              className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
