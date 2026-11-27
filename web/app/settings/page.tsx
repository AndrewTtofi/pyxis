"use client";

import Link from "next/link";

import { AppShell, PageHeader } from "@/components/app-shell";
import { Section } from "@/components/section";
import { AccountTypeSettings } from "@/components/settings/account-type";
import { BankConnection } from "@/components/settings/bank-connection";
import { ConnectedServices } from "@/components/settings/connected-services";
import { DataPrivacy } from "@/components/settings/data-privacy";
import { ProfileForm } from "@/components/settings/profile-form";
import { MoreDetails } from "@/components/ui/decision";
import { PageTabs } from "@/components/ui/page-tabs";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell requireConnection={false}>
      <PageHeader title={t("prefs.title")} subtitle={t("prefs.subtitle")} />
      <PageTabs
        className="max-w-3xl"
        label={t("prefs.tabs")}
        tabs={[
          { id: "profile", label: t("prefs.tab.profile"), content: <ProfileForm part="business" /> },
          { id: "cushion", label: t("prefs.tab.cushion"), anchors: ["alerts", "buffer"], content: <ProfileForm part="prefs" /> },
          {
            id: "bank",
            label: t("prefs.tab.bank"),
            content: (
              <div className="space-y-10">
                <BankConnection />
                <MoreDetails summary={t("prefs.services.more")}>
                  <ConnectedServices />
                </MoreDetails>
                <Section title={t("prefs.statement.title")} subtitle={t("prefs.statement.subtitle")}>
                  <Link
                    href="/import"
                    className="inline-flex min-h-11 items-center rounded-md border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
                  >
                    {t("prefs.statement.cta")}
                  </Link>
                </Section>
              </div>
            ),
          },
          {
            id: "account",
            label: t("prefs.tab.account"),
            anchors: ["account-type"],
            content: (
              <div className="space-y-10">
                <AccountTypeSettings />
                <DataPrivacy />
              </div>
            ),
          },
        ]}
      />
    </AppShell>
  );
}
