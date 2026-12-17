"use client";

import { useEffect } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

export type ToastTone = "success" | "info" | "error";

export interface ToastItem {
  id: string;
  message: string;
  tone: ToastTone;
}

interface ToastProps {
  item: ToastItem;
  onDismiss: (id: string) => void;
}

const TONE_STYLES: Record<ToastTone, string> = {
  success: "border-emerald-200 bg-white text-[#0B1B3F]",
  info: "border-sky-200 bg-white text-[#0B1B3F]",
  error: "border-rose-200 bg-white text-[#0B1B3F]",
};

const TONE_ICONS: Record<ToastTone, typeof CheckCircle2> = {
  success: CheckCircle2,
  info: Info,
  error: AlertCircle,
};

const TONE_ICON_COLORS: Record<ToastTone, string> = {
  success: "text-emerald-600",
  info: "text-sky-600",
  error: "text-rose-600",
};

function Toast({ item, onDismiss }: ToastProps) {
  useEffect(() => {
    const timeout = window.setTimeout(() => onDismiss(item.id), 5500);
    return () => window.clearTimeout(timeout);
  }, [item.id, onDismiss]);

  const Icon = TONE_ICONS[item.tone];

  return (
    <div
      role={item.tone === "error" ? "alert" : "status"}
      className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-2xl border px-4 py-3.5 shadow-[0_18px_45px_-18px_rgba(15,35,75,0.35)] ${TONE_STYLES[item.tone]}`}
    >
      <Icon
        size={19}
        className={`mt-0.5 shrink-0 ${TONE_ICON_COLORS[item.tone]}`}
        aria-hidden="true"
      />
      <p className="flex-1 text-sm font-medium leading-5">{item.message}</p>
      <button
        type="button"
        onClick={() => onDismiss(item.id)}
        className="-mr-1 cursor-pointer rounded-lg p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
        aria-label="Dismiss notification"
      >
        <X size={15} aria-hidden="true" />
      </button>
    </div>
  );
}

interface ToastStackProps {
  toasts: ToastItem[];
  onDismiss: (id: string) => void;
}

export function ToastStack({ toasts, onDismiss }: ToastStackProps) {
  if (toasts.length === 0) return null;

  return (
    <div
      className="pointer-events-none fixed bottom-5 right-4 z-[80] flex w-[calc(100%-2rem)] flex-col gap-2.5 sm:right-6 sm:w-auto"
      aria-live="polite"
      aria-atomic="false"
    >
      {toasts.map((toast) => (
        <Toast key={toast.id} item={toast} onDismiss={onDismiss} />
      ))}
    </div>
  );
}
