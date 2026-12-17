"use client";

import type { ComponentType, ReactNode } from "react";
import Modal from "@/components/common/Modal";

type SettlementModalSize = "md" | "lg" | "xl";

interface SettlementModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  size?: SettlementModalSize;
  children: ReactNode;
}

/**
 * Small adapter around the shared Modal.
 *
 * Agent 1's Modal may name its visibility prop `open` or `isOpen`. Both are
 * passed so the settlement page works with either shared contract.
 */
const SharedModal = Modal as unknown as ComponentType<Record<string, unknown>>;

export function SettlementModal({
  open,
  onClose,
  title,
  size = "lg",
  children,
}: SettlementModalProps) {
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
