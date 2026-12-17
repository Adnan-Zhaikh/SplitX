import AuthLinks from "./AuthLinks";

export default function CallToAction() {
  return (
    <section aria-labelledby="cta-heading" className="px-5 pb-20 sm:px-8 lg:pb-24">
      <div className="relative mx-auto max-w-6xl overflow-hidden rounded-[2rem] bg-navy-900 px-6 py-14 text-center sm:px-12 sm:py-20">
        <div
          aria-hidden="true"
          className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-brand-600/30 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="absolute -bottom-24 -left-16 h-64 w-64 rounded-full bg-violet-500/20 blur-3xl"
        />
        <div className="relative">
          <h2 id="cta-heading" className="mx-auto max-w-2xl text-3xl font-bold tracking-tight text-white sm:text-4xl">
            Ready to stop doing the math?
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-lg text-white/70">
            Create a group, add your first expense and let SplitX keep everyone square.
          </p>
          <div className="mt-9 flex justify-center">
            <AuthLinks variant="dark" />
          </div>
        </div>
      </div>
    </section>
  );
}
