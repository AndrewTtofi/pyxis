import { AppShell } from "@/components/app-shell";
import { AllTransactions } from "@/components/transactions/all-transactions";

export default function Page() {
  return (
    <AppShell>
      <AllTransactions workspace="personal" />
    </AppShell>
  );
}
