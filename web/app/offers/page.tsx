"use client";

import { NextMoves } from "@/components/actions/next-moves";
import { AppShell } from "@/components/app-shell";
import { OffersView } from "@/components/offers/offers-view";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell>
      <OffersView
        side="business"
        extra={
          <NextMoves
            workspace="business"
            filter={(a) => a.kind === "tender" || a.kind === "shop"}
            title={t("moves.here")}
            subtitle=""
            shown={2}
            hideWhenEmpty
            testId="offers-next-moves"
          />
        }
      />
    </AppShell>
  );
}
