"use client";

import { useRef, useState } from "react";
import { QRCodeCanvas } from "qrcode.react";
import { Check, Copy, Download, RefreshCw, Share2 } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import Loader from "@/components/common/Loader";

export interface QRInvitationProps {
  /** Invitation link. Shows a loader while null. */
  inviteUrl: string | null;
  groupName: string;
  loading?: boolean;
  error?: string | null;
  /** Shows a "New link" button when provided. */
  onRegenerate?: () => void;
}

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(area);
      return ok;
    } catch {
      return false;
    }
  }
}

export default function QRInvitation({ inviteUrl, groupName, loading = false, error = null, onRegenerate }: QRInvitationProps) {
  const qrWrapRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    if (!inviteUrl) return;
    const ok = await copyText(inviteUrl);
    if (ok) {
      setCopied(true);
      setStatus({ tone: "ok", text: "Link copied." });
      window.setTimeout(() => setCopied(false), 2000);
    } else {
      setStatus({ tone: "error", text: "Couldn't copy automatically. Select the link and copy it manually." });
    }
  }

  function handleDownload() {
    const canvas = qrWrapRef.current?.querySelector("canvas");
    if (!canvas) {
      setStatus({ tone: "error", text: "The QR code isn't ready yet." });
      return;
    }
    canvas.toBlob((blob) => {
      if (!blob) {
        setStatus({ tone: "error", text: "Couldn't create the QR image. Try again." });
        return;
      }
      const slug = groupName.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "group";
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${slug}-invite-qr.png`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setStatus({ tone: "ok", text: "QR code downloaded." });
    }, "image/png");
  }

  async function handleShare() {
    if (!inviteUrl) return;
    if (typeof navigator.share === "function") {
      try {
        await navigator.share({ title: `Join ${groupName} on SplitX`, text: `Join ${groupName} on SplitX`, url: inviteUrl });
      } catch (shareError) {
        if (!(shareError instanceof DOMException && shareError.name === "AbortError")) {
          setStatus({ tone: "error", text: "Couldn't open the share sheet. Copy the link instead." });
        }
      }
      return;
    }
    const ok = await copyText(inviteUrl);
    setStatus(
      ok
        ? { tone: "ok", text: "Sharing isn't supported in this browser, so the link was copied instead." }
        : { tone: "error", text: "Sharing isn't supported here. Select the link and copy it manually." },
    );
  }

  if (error) {
    return (
      <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
        {error}
        {onRegenerate && (
          <Button className="ml-3" size="sm" variant="secondary" onClick={onRegenerate}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  if (loading || !inviteUrl) {
    return (
      <div className="flex justify-center py-12">
        <Loader label="Creating invitation link" />
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center gap-5">
      <div ref={qrWrapRef} className="rounded-2xl border border-slate-200 p-4 shadow-card" style={{ background: "#fff" }}>
        <QRCodeCanvas
          value={inviteUrl}
          size={512}
          marginSize={2}
          level="M"
          fgColor="#0f1d40"
          bgColor="#ffffff"
          title={`QR code to join ${groupName}`}
          style={{ width: 192, height: 192 }}
        />
      </div>

      <Input
        wrapperClassName="w-full"
        label="Invitation link"
        readOnly
        value={inviteUrl}
        onFocus={(event) => event.currentTarget.select()}
        rightElement={
          <button
            type="button"
            onClick={handleCopy}
            aria-label="Copy invitation link"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-semibold text-navy-900 hover:bg-slate-200"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
            {copied ? "Copied" : "Copy"}
          </button>
        }
        className="pr-24"
      />

      <div className="flex w-full flex-wrap justify-center gap-3">
        <Button variant="secondary" onClick={handleDownload} leftIcon={<Download className="h-4 w-4" aria-hidden="true" />}>
          Download QR
        </Button>
        <Button variant="secondary" onClick={handleShare} leftIcon={<Share2 className="h-4 w-4" aria-hidden="true" />}>
          Share link
        </Button>
        {onRegenerate && (
          <Button variant="ghost" onClick={onRegenerate} leftIcon={<RefreshCw className="h-4 w-4" aria-hidden="true" />}>
            New link
          </Button>
        )}
      </div>

      <p
        aria-live="polite"
        className={`min-h-5 text-sm ${status?.tone === "error" ? "text-rose-600" : "text-brand-700"}`}
      >
        {status?.text}
      </p>
    </div>
  );
}
