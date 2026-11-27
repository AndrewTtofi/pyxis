import type { Metadata } from "next";
import { Suspense } from "react";

import { JoinView } from "@/components/staff/join-view";

// Public: an employee's invitation from their employer. Outside the app shell, no login.
export const metadata: Metadata = {
  title: "Your free Pyxis · Pyxis",
  description: "Your employer gives you Pyxis for free, with a free Bank of Cyprus salary account.",
  robots: { index: false, follow: false },
};

export default function Page() {
  return (
    <Suspense fallback={<div className="min-h-full flex-1" />}>
      <JoinView />
    </Suspense>
  );
}
