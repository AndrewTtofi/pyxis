"use client";

import { useState } from "react";

import { useAccountType } from "@/components/app-shell";
import { Section } from "@/components/section";
import { Panel, linkButton } from "@/components/settings/parts";
import { ACCOUNT_TYPES, type AccountType, saveAccountType } from "@/lib/account-type";
import { useI18n } from "@/lib/i18n";
import type { Messages } from "@/lib/messages/en";
import { cn } from "@/lib/utils";

const LABELS: Record<AccountType, { label: keyof Messages; note: keyof Messages }> = {
  business: { label: "prefs.account.business", note: "prefs.account.businessNote" },
  personal: { label: "prefs.account.personal", note: "prefs.account.personalNote" },
  both: { label: "prefs.account.both", note: "prefs.account.bothNote" },
};

/** Business only, personal only, or both: decides which side of the app (and the assistant) is shown. */
export function AccountTypeSettings() {
  const { t } = useI18n();
  const saved = useAccountType();
  const [picked, setPicked] = useState<AccountType | null>(null);
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">("idle");
  const choice = picked ?? saved;
  const dirty = choice !== saved;

  async function save() {
    setState("busy");
    try {
      await saveAccountType(choice);
      setPicked(null);
      setState("done");
    } catch {
      setState("error");
    }
  }

  return (
    <div id="account-type" className="scroll-mt-24">
      <Section title={t("prefs.account.title")} subtitle={t("prefs.account.subtitle")}>
        <Panel>
          <fieldset className="min-w-0" disabled={state === "busy"}>
            <legend className="sr-only">{t("prefs.account.title")}</legend>
            <div className="grid gap-2 sm:grid-cols-3">
              {ACCOUNT_TYPES.map((v) => {
                const on = v === choice;
                return (
                  <label
                    key={v}
                    className={cn(
                      "flex min-w-0 cursor-pointer items-start gap-2.5 rounded-lg border p-3 transition-colors",
                      on ? "border-verdigris-deep bg-accent" : "border-border hover:bg-muted",
                    )}
                  >
                    <input
                      type="radio"
                      name="settings-account-type"
                      value={v}
                      checked={on}
                      onChange={() => {
                        setPicked(v);
                        setState("idle");
                      }}
                      className="mt-0.5 size-4 shrink-0 accent-verdigris-deep"
                    />
                    <span className="min-w-0">
                      <span className="block text-sm font-semibold break-words text-ink">{t(LABELS[v].label)}</span>
                      <span className="block text-xs break-words text-muted-foreground">{t(LABELS[v].note)}</span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => void save()}
              disabled={!dirty || state === "busy"}
              className={cn(linkButton, "bg-ink text-white hover:bg-verdigris-deep")}
            >
              {state === "busy" ? t("prefs.account.saving") : t("prefs.account.save")}
            </button>
            {state === "done" && (
              <p role="status" className="text-sm font-medium text-verdigris-deep">
                {t("prefs.account.saved")}
              </p>
            )}
            {state === "error" && (
              <p role="alert" className="text-sm font-medium text-shortfall">
                {t("prefs.account.failed")}
              </p>
            )}
          </div>
        </Panel>
      </Section>
    </div>
  );
}
