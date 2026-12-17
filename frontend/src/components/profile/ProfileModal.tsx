"use client";

import type { ComponentType, ReactNode } from "react";
import Modal from "@/components/common/Modal";

interface ProfileModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  size?: "md" | "lg" | "xl";
  children: ReactNode;
}

/**
 * Adapter around the shared Modal. Passes both `open` and `isOpen` so it works
 * with either shared prop name. The shared Modal renders its own title and
 * close button.
 */
const SharedModal = Modal as unknown as ComponentType<Record<string, unknown>>;

export function ProfileModal({
  open,
  onClose,
  title,
  size = "md",
  children,
}: ProfileModalProps) {
  return (
    <SharedModal
      open={open}
      isOpen={open}
      onClose={onClose}
      title={title}
      size={size}
      footer={null}
    >
      {children}
    </SharedModal>
  );
}
