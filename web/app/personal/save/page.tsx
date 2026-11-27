import { AppShell } from "@/components/app-shell";
import { MobilityNudge } from "@/components/personal/mobility-nudge";
import { SaveView } from "@/components/personal/save";

export default function Page() {
  return (
    <AppShell>
      <SaveView />
      <MobilityNudge />
    </AppShell>
  );
}
