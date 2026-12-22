import Link from "next/link";
import { ChevronRight, HandCoins, PlusCircle, ScanLine, UserPlus, Users, type LucideIcon } from "lucide-react";

export interface QuickActionsProps {
  onAddExpense: () => void;
  onScanReceipt: () => void;
  onCreateGroup: () => void;
  onInviteFriends: () => void;
}

const CARD =
  "group flex w-full items-center gap-4 rounded-2xl border border-slate-100 bg-white p-4 text-left shadow-card transition-colors hover:border-slate-200";

function ActionBody({
  icon: Icon,
  tint,
  title,
  description,
}: {
  icon: LucideIcon;
  tint: string;
  title: string;
  description: string;
}) {
  return (
    <>
      <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${tint}`}>
        <Icon className="h-6 w-6" aria-hidden="true" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold text-navy-900">{title}</span>
        <span className="mt-0.5 block text-sm text-slate-500">{description}</span>
      </span>
      <ChevronRight className="h-5 w-5 shrink-0 text-slate-300 group-hover:text-slate-500" aria-hidden="true" />
    </>
  );
}

export default function QuickActions({ onAddExpense, onScanReceipt, onCreateGroup, onInviteFriends }: QuickActionsProps) {
  return (
    <section aria-labelledby="quick-actions-heading">
      <h3 id="quick-actions-heading" className="mb-4 text-lg font-bold text-navy-900">
        Quick actions
      </h3>
      <div className="flex flex-col gap-3">
        <button type="button" onClick={onAddExpense} className={CARD}>
          <ActionBody
            icon={PlusCircle}
            tint="bg-pastel-mint text-brand-700"
            title="Add expense"
            description="Record a bill and split it with your group."
          />
        </button>
        <button type="button" onClick={onScanReceipt} className={CARD}>
          <ActionBody
            icon={ScanLine}
            tint="bg-pastel-lavender text-violet-600"
            title="Scan receipt"
            description="Upload a bill photo and we'll read the total."
          />
        </button>
        <button type="button" onClick={onCreateGroup} className={CARD}>
          <ActionBody
            icon={Users}
            tint="bg-pastel-mint text-brand-700"
            title="Create group"
            description="Start a group for a trip, home or night out."
          />
        </button>
        <Link href="/settlement" className={CARD}>
          <ActionBody
            icon={HandCoins}
            tint="bg-pastel-peach text-orange-600"
            title="Settle up"
            description="See who to pay and who owes you."
          />
        </Link>
        <button type="button" onClick={onInviteFriends} className={CARD}>
          <ActionBody
            icon={UserPlus}
            tint="bg-pastel-sky text-navy-700"
            title="Invite friends"
            description="Add friends, share a link or a QR code."
          />
        </button>
      </div>
    </section>
  );
}
