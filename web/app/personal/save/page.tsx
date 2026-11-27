"use client";

import { NextMoves } from "@/components/actions/next-moves";
import { AppShell } from "@/components/app-shell";
import { MobilityNudge } from "@/components/personal/mobility-nudge";
import { SaveView } from "@/components/personal/save";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <SaveView />
      <NextMoves
        workspace="personal"
        filter={(a) => a.kind === "standing_order" || a.kind === "bill"}
        title={t("moves.here")}
        subtitle=""
        shown={3}
        hideWhenEmpty
        className="mt-10"
        testId="save-next-moves"
      />
      <MobilityNudge />
    </AppShell>
  );
}
