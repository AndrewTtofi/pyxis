import type { Metadata } from "next";

import { Deck } from "./deck";

export const metadata: Metadata = { title: "Tameio: pitch" };

export default function PitchPage() {
  return <Deck />;
}
