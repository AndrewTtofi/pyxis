import { AppShell } from "@/components/app-shell";
import { OffersView } from "@/components/offers/offers-view";

export default function Page() {
  return (
    <AppShell>
      <OffersView side="personal" />
    </AppShell>
  );
}
