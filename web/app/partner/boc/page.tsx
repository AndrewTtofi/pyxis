import type { Metadata } from "next";

import { BocPortal } from "@/components/partner-boc/portal";

export const metadata: Metadata = { title: "Bank of Cyprus partner portal (demo) · Pyxis" };

/** Separate from the customer app: no sidebar, its own header, signed in with the partner key. */
export default function Page() {
  return (
    <div className="dense">
      <BocPortal />
    </div>
  );
}
