import { ArrowDownLeft, ArrowUpRight, Check, ScanLine, Sparkles } from "lucide-react";
import AuthLinks from "./AuthLinks";

const RECEIPT_ITEMS = [
  { name: "Butter chicken", price: "₹420", who: "AS", tint: "bg-brand-600" },
  { name: "Paneer tikka", price: "₹360", who: "RK", tint: "bg-violet-500" },
  { name: "Garlic naan x4", price: "₹240", who: "All", tint: "bg-navy-700" },
];

/** Illustrative product preview built from the app's own design tokens. */
function ProductPreview() {
  return (
    <div className="relative mx-auto w-full max-w-md" aria-hidden="true">
      <div className="absolute -inset-6 -z-10 rounded-[2.5rem] bg-gradient-to-br from-pastel-mint via-pastel-sky to-pastel-lavender opacity-80 blur-2xl" />

      {/* Receipt scanner card */}
      <div className="rounded-3xl border border-slate-100 bg-white p-5 shadow-card">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-pastel-lavender text-violet-600">
              <ScanLine className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm font-bold text-navy-900">Dinner at Spice Route</p>
              <p className="text-xs text-slate-500">Receipt scanned · 3 items found</p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-pastel-mint px-2.5 py-1 text-xs font-semibold text-brand-700">
            <Sparkles className="h-3 w-3" />
            AI
          </span>
        </div>

        <ul className="mt-4 divide-y divide-slate-100 rounded-2xl bg-slate-50/70 px-4">
          {RECEIPT_ITEMS.map((item) => (
            <li key={item.name} className="flex items-center justify-between py-3">
              <span className="text-sm font-medium text-navy-900">{item.name}</span>
              <span className="flex items-center gap-3">
                <span className="text-sm font-semibold text-navy-900">{item.price}</span>
                <span
                  className={`flex h-7 min-w-7 items-center justify-center rounded-full px-1.5 text-[10px] font-bold text-white ${item.tint}`}
                >
                  {item.who}
                </span>
              </span>
            </li>
          ))}
        </ul>

        <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-4">
          <span className="text-sm text-slate-500">Total · split 4 ways</span>
          <span className="text-lg font-bold text-navy-900">₹1,020</span>
        </div>
      </div>

      {/* Floating balance cards */}
      <div className="-mt-4 ml-auto flex w-[88%] gap-3">
        <div className="flex-1 rounded-2xl bg-pastel-mint p-4 shadow-card">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
            <ArrowDownLeft className="h-4 w-4" />
          </span>
          <p className="mt-3 text-xs font-medium text-slate-500">You are owed</p>
          <p className="text-xl font-bold text-brand-700">₹765</p>
        </div>
        <div className="flex-1 rounded-2xl bg-[#f8f0e6] p-4 shadow-card">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#b4814f] text-white">
            <ArrowUpRight className="h-4 w-4" />
          </span>
          <p className="mt-3 text-xs font-medium text-slate-500">You owe</p>
          <p className="text-xl font-bold text-[#7a4f27]">₹250</p>
        </div>
      </div>

      <div className="mt-4 flex w-fit items-center gap-2 rounded-full border border-slate-100 bg-white py-2 pl-2 pr-4 shadow-card">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-600 text-white">
          <Check className="h-4 w-4" />
        </span>
        <span className="text-xs font-semibold text-navy-900">Settled with Riya</span>
      </div>
    </div>
  );
}

export default function Hero() {
  return (
    <section className="relative overflow-hidden">
      <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-14 sm:px-8 lg:grid-cols-2 lg:gap-10 lg:pb-28 lg:pt-20">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full bg-pastel-mint px-3.5 py-1.5 text-sm font-semibold text-brand-700">
            <ScanLine className="h-4 w-4" aria-hidden="true" />
            Now with AI receipt scanning
          </span>
          <h1 className="mt-6 text-4xl font-extrabold leading-[1.1] tracking-tight text-navy-900 sm:text-5xl lg:text-6xl">
            Split bills without the <span className="text-brand-600">awkward math.</span>
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-500">
            SplitX keeps track of shared expenses for trips, flats and nights out. Scan a receipt, assign each item,
            and see exactly who owes what.
          </p>
          <div className="mt-9">
            <AuthLinks variant="hero" />
          </div>
          <p className="mt-5 text-sm text-slate-500">Free to use. No spreadsheets, no chasing friends.</p>
        </div>

        <ProductPreview />
      </div>
    </section>
  );
}
