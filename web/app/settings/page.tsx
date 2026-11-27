"use client";

import { AppShell, PageHeader } from "@/components/app-shell";
import { BankConnection } from "@/components/settings/bank-connection";
import { ConnectedServices } from "@/components/settings/connected-services";
import { DataPrivacy } from "@/components/settings/data-privacy";
import { ProfileForm } from "@/components/settings/profile-form";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t } = useI18n();
  return (
    <AppShell requireConnection={false}>
      <PageHeader title={t("prefs.title")} subtitle={t("prefs.subtitle")} />
      <div className="max-w-3xl space-y-10">
        <BankConnection />
        <ProfileForm />
        <ConnectedServices />
        <DataPrivacy />
      </div>
    </AppShell>
  );
}
