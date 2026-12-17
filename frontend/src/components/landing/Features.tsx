import { HandCoins, QrCode, ReceiptText, ScanLine, type LucideIcon } from "lucide-react";

interface Feature {
  icon: LucideIcon;
  title: string;
  description: string;
  card: string;
  tile: string;
}

const FEATURES: Feature[] = [
  {
    icon: ScanLine,
    title: "AI receipt scanner",
    description: "Take a photo of the bill and SplitX pulls out every item and price, so nobody types a thing.",
    card: "bg-pastel-lavender",
    tile: "bg-white text-violet-600",
  },
  {
    icon: ReceiptText,
    title: "Split it your way",
    description: "Share a bill equally or assign each item to the people who actually had it. Fair for everyone.",
    card: "bg-pastel-mint",
    tile: "bg-white text-brand-700",
  },
  {
    icon: QrCode,
    title: "Groups and QR invites",
    description: "Create a group for a trip, home or night out, then invite friends with a link or a QR code.",
    card: "bg-pastel-sky",
    tile: "bg-white text-navy-700",
  },
  {
    icon: HandCoins,
    title: "Settle up in one place",
    description: "See who to pay and who owes you, send payment requests and mark balances as settled.",
    card: "bg-pastel-peach",
    tile: "bg-white text-orange-600",
  },
];

export default function Features() {
  return (
    <section id="features" aria-labelledby="features-heading" className="scroll-mt-16 bg-slate-50/60 py-20 lg:py-24">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-bold uppercase tracking-wider text-brand-600">Features</p>
          <h2 id="features-heading" className="mt-3 text-3xl font-bold tracking-tight text-navy-900 sm:text-4xl">
            Everything a group needs to stay square
          </h2>
          <p className="mt-4 text-lg text-slate-500">
            From the first dinner to the final payment, SplitX handles the boring part.
          </p>
        </div>

        <div className="mt-14 grid gap-5 sm:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, description, card, tile }) => (
            <article key={title} className={`rounded-3xl p-7 ${card}`}>
              <span className={`flex h-12 w-12 items-center justify-center rounded-xl shadow-sm ${tile}`}>
                <Icon className="h-6 w-6" aria-hidden="true" />
              </span>
              <h3 className="mt-6 text-xl font-bold text-navy-900">{title}</h3>
              <p className="mt-2 leading-relaxed text-slate-600">{description}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
