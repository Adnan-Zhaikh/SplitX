import type { Metadata } from "next";
import CallToAction from "@/components/landing/CallToAction";
import Features from "@/components/landing/Features";
import Footer from "@/components/landing/Footer";
import Hero from "@/components/landing/Hero";
import HowItWorks from "@/components/landing/HowItWorks";
import LandingNav from "@/components/landing/LandingNav";

export const metadata: Metadata = {
  title: { absolute: "SplitX · Split group expenses without the awkward math" },
  description: "Scan receipts, split bills with friends and settle up. SplitX keeps group expenses fair and simple.",
};

/** Public landing page. Signed-in visitors see an "Open dashboard" link instead of the sign-up buttons. */
export default function HomePage() {
  return (
    <>
      <LandingNav />
      <main>
        <Hero />
        <Features />
        <HowItWorks />
        <CallToAction />
      </main>
      <Footer />
    </>
  );
}
