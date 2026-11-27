import type { Metadata } from "next";

import { Deck } from "./deck";

export const metadata: Metadata = { title: "Pyxis: pitch" };

export default function PitchPage() {
  return (
    <div className="dense">
      <Deck />
    </div>
  );
}
