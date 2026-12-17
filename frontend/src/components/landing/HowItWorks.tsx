const STEPS = [
  {
    title: "Create a group",
    description: "Name it, pick the type and invite friends with a link or QR code.",
  },
  {
    title: "Add expenses",
    description: "Enter an amount or scan the receipt, then choose who shares each item.",
  },
  {
    title: "Settle up",
    description: "SplitX shows the balances. Pay, request payment and clear what is owed.",
  },
];

export default function HowItWorks() {
  return (
    <section id="how-it-works" aria-labelledby="how-heading" className="scroll-mt-16 py-20 lg:py-24">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-bold uppercase tracking-wider text-brand-600">How it works</p>
          <h2 id="how-heading" className="mt-3 text-3xl font-bold tracking-tight text-navy-900 sm:text-4xl">
            Scan. Split. Settle.
          </h2>
        </div>

        <ol className="mt-14 grid gap-10 md:grid-cols-3 md:gap-8">
          {STEPS.map(({ title, description }, index) => (
            <li key={title} className="relative">
              <span className="flex h-12 w-12 items-center justify-center rounded-full bg-navy-900 text-lg font-bold text-white">
                {index + 1}
              </span>
              {index < STEPS.length - 1 && (
                <span
                  aria-hidden="true"
                  className="absolute left-16 right-0 top-6 hidden border-t-2 border-dashed border-slate-200 md:block"
                />
              )}
              <h3 className="mt-5 text-xl font-bold text-navy-900">{title}</h3>
              <p className="mt-2 leading-relaxed text-slate-500">{description}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
