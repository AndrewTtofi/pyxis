import type { Metadata } from "next";
import { Suspense } from "react";

import { PayView } from "@/components/pay/pay-view";

// Public test checkout for the mock JCC gateway: outside the app shell, no bank connection needed.
export const metadata: Metadata = {
  title: "Test payment · Pyxis",
  description: "Pyxis's test payment page for the mock JCC gateway. No real money moves.",
  robots: { index: false, follow: false },
};

export default function Page() {
  return (
    <Suspense fallback={<div className="min-h-full flex-1" />}>
      <PayView />
    </Suspense>
  );
}
