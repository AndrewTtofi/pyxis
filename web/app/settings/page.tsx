"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { AccountTypeSettings } from "@/components/settings/account-type";
import { BankConnection } from "@/components/settings/bank-connection";
import { ConnectedServices } from "@/components/settings/connected-services";
import { DataPrivacy } from "@/components/settings/data-privacy";
import { ProfileForm } from "@/components/settings/profile-form";
import { Section } from "@/components/section";
import { useI18n } from "@/lib/i18n";
import Link from "next/link";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell requireConnection={false}>
      <PageHeader title={t("prefs.title")} subtitle={t("prefs.subtitle")} />
      <div className="max-w-3xl space-y-10">
        <BankConnection />
        <AccountTypeSettings />
        <ProfileForm />
        <ConnectedServices />
        <Section title={t("prefs.statement.title")} subtitle={t("prefs.statement.subtitle")}>
          <Link
            href="/import"
            className="inline-flex min-h-10 items-center rounded-md border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
          >
            {t("prefs.statement.cta")}
          </Link>
        </Section>
        <DataPrivacy />
      </div>
    </AppShell>
  );
}
