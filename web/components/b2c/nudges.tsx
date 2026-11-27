"use client";

import { PyxisSuggests } from "@/components/b2c/ui";
import { useMoney } from "@/components/personal/ui";
import { BIG_GOALS_PATH, type BigGoals, STAFF_PATH, type StaffOverview } from "@/lib/b2c-api";
import { useI18n } from "@/lib/i18n";
import { useApi } from "@/lib/use-api";

/** After payroll: "Your 6 staff could bank with Bank of Cyprus for free. Invite them?" */
export function StaffNudge({ className }: { className?: string }) {
  const { t } = useI18n();
  const { data } = useApi<StaffOverview>(STAFF_PATH);
  if (!data || data.counts.at_boc >= data.counts.total || data.counts.invited >= data.counts.total) return null;
  return <PyxisSuggests className={className} text={t("staff.nudge", { count: data.counts.total })} href="/staff" cta={t("staff.nudge.cta")} testId="staff-nudge" />;
}

/** Personal home: "At this pace you're ready for a mortgage pre-approval in 14 months", or how to
 * start saving for a home deposit. */
export function GoalNudge({ className }: { className?: string }) {
  const { t, lang, locale } = useI18n();
  const money = useMoney();
  const { data } = useApi<BigGoals>(BIG_GOALS_PATH);
  if (!data) return null;
  const el = lang === "el";
  const g = data.goals[0];
  if (g) {
    return (
      <PyxisSuggests
        className={className}
        text={el ? g.readiness.sentence_el : g.readiness.sentence_en}
        href={`/personal/goals?goal=${g.id}`}
        cta={t("nav.p.goals")}
        testId="goal-nudge"
      />
    );
  }
  const home = data.big.find((x) => x.key === "home");
  if (!home) return null;
  const when = new Intl.DateTimeFormat(locale, { month: "long", year: "numeric" }).format(new Date(`${home.example.ready_by}T12:00:00`));
  return (
    <PyxisSuggests
      className={className}
      text={`${el ? home.name_el : home.name_en}: ${t("goals.preview", { deposit: money(home.example.deposit_cents), monthly: money(home.example.monthly_cents), date: when })}`}
      href="/personal/goals?template=home"
      cta={t("nav.p.goals")}
      testId="goal-nudge"
    />
  );
}
