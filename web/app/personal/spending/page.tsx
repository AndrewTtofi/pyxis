import { AppShell } from "@/components/app-shell";
import { SpendingView } from "@/components/personal/spending";

export default function Page() {
  return (
    <AppShell>
      <SpendingView />
    </AppShell>
  );
}
