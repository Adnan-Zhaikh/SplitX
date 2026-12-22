"use client";

import type { ReactNode } from "react";
import Modal from "@/components/common/Modal";

type SettlementModalSize = "md" | "lg" | "xl";

interface SettlementModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  size?: SettlementModalSize;
  children: ReactNode;
}

/** The settlement dialogs render their own footers, so this is the shared Modal without one. */
export function SettlementModal({ open, onClose, title, size = "lg", children }: SettlementModalProps) {
  return (
    <Modal open={open} onClose={onClose} title={title} size={size === "xl" ? "lg" : size}>
      {children}
    </Modal>
  );
}
