import type { Metadata } from "next";

import { JiniusPortal } from "@/components/partner-jinius/portal";

export const metadata: Metadata = { title: "Jinius partner portal (demo)" };

/** Jinius's own view of what Pyxis customers sent with consent. No customer shell. */
export default function Page() {
  return (
    <div className="dense">
      <JiniusPortal />
    </div>
  );
}
