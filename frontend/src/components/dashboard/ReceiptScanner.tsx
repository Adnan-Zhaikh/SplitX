"use client";

import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { ImagePlus, ScanLine } from "lucide-react";
import Button from "@/components/common/Button";
import Modal from "@/components/common/Modal";
import type { Receipt } from "@/types/expense";
import DemoNotice from "./DemoNotice";
import { formatCurrency } from "./format";
import { mockApi } from "./mockData";

export interface ReceiptScannerProps {
  open: boolean;
  onClose: () => void;
}

const MAX_BYTES = 10 * 1024 * 1024;

export default function ReceiptScanner({ open, onClose }: ReceiptScannerProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const runRef = useRef(0);
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    if (open) return;
    runRef.current += 1; // ignore any scan still running
    setFile(null);
    setError(null);
    setReceipt(null);
    setScanning(false);
    setDragging(false);
  }, [open]);

  function chooseFile(candidate: File | undefined) {
    if (!candidate) return;
    if (!candidate.type.startsWith("image/")) {
      setError("That file isn't an image. Choose a JPG, PNG or WebP photo of the receipt.");
      return;
    }
    if (candidate.size > MAX_BYTES) {
      setError("That image is larger than 10 MB. Choose a smaller photo.");
      return;
    }
    setError(null);
    setReceipt(null);
    setFile(candidate);
  }

  function onInputChange(event: ChangeEvent<HTMLInputElement>) {
    chooseFile(event.target.files?.[0]);
    event.target.value = ""; // lets the same file be picked again
  }

  function onDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    chooseFile(event.dataTransfer.files?.[0]);
  }

  async function handleScan() {
    if (!file) return;
    const run = ++runRef.current;
    setScanning(true);
    setError(null);
    try {
      const result = await mockApi.scanReceipt(file);
      if (run === runRef.current) setReceipt(result);
    } catch {
      if (run === runRef.current) setError("Couldn't scan this receipt. Try again or choose a clearer photo.");
    } finally {
      if (run === runRef.current) setScanning(false);
    }
  }

  function scanAnother() {
    setReceipt(null);
    setFile(null);
    setError(null);
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="AI receipt scanner"
      description="Choose a photo of a bill and we'll pull out the expense details."
      size="lg"
      footer={
        receipt ? (
          <>
            <Button variant="secondary" onClick={scanAnother}>
              Scan another
            </Button>
            <Button onClick={onClose}>Done</Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button
              onClick={handleScan}
              loading={scanning}
              disabled={!file}
              leftIcon={<ScanLine className="h-4 w-4" aria-hidden="true" />}
            >
              {scanning ? "Scanning…" : "Scan receipt"}
            </Button>
          </>
        )
      }
    >
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="sr-only"
        tabIndex={-1}
        aria-label="Choose receipt image"
        onChange={onInputChange}
      />

      {error && (
        <p role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </p>
      )}

      {!file ? (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex w-full flex-col items-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-colors ${
            dragging ? "border-brand-600 bg-brand-50" : "border-slate-200 hover:border-slate-300 hover:bg-slate-50"
          }`}
        >
          <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-pastel-lavender text-violet-600">
            <ImagePlus className="h-6 w-6" aria-hidden="true" />
          </span>
          <span className="mt-4 font-semibold text-navy-900">Choose a receipt image</span>
          <span className="mt-1 text-sm text-slate-500">
            Drag and drop, or click to browse. JPG, PNG or WebP, up to 10 MB.
          </span>
        </button>
      ) : (
        <div className="rounded-2xl border border-slate-200 p-4">
          <div className="flex items-center justify-between gap-4">
            <p className="truncate text-sm font-medium text-navy-900">{file.name}</p>
            {!scanning && !receipt && (
              <Button variant="ghost" size="sm" onClick={() => inputRef.current?.click()}>
                Change image
              </Button>
            )}
          </div>
          {previewUrl && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={previewUrl}
              alt="Selected receipt preview"
              className="mt-3 max-h-64 w-full rounded-xl bg-slate-50 object-contain"
            />
          )}
        </div>
      )}

      {receipt && (
        <div className="mt-5 space-y-4">
          <DemoNotice>
            Sample result. The scanning service isn&apos;t connected yet, so these details were not read from your image.
          </DemoNotice>
          <div className="rounded-2xl border border-slate-200 p-4">
            <p className="text-sm text-slate-500">Merchant</p>
            <p className="font-semibold text-navy-900">{receipt.merchant}</p>
            <ul className="mt-4 divide-y divide-slate-100 text-sm">
              {receipt.items.map((item) => (
                <li key={item.id} className="flex items-center justify-between py-2.5">
                  <span className="text-navy-900">
                    {item.name} <span className="text-slate-400">x{item.quantity}</span>
                  </span>
                  <span className="font-medium text-navy-900">{formatCurrency(item.price * item.quantity)}</span>
                </li>
              ))}
            </ul>
            <div className="mt-2 flex items-center justify-between border-t border-slate-200 pt-3">
              <span className="font-semibold text-navy-900">Total</span>
              <span className="text-lg font-bold text-navy-900">{formatCurrency(receipt.total ?? 0)}</span>
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
}
