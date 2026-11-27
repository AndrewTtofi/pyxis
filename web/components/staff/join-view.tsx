"use client";

import { ArrowRight, Check, CircleCheck, Landmark, Loader2, Sparkles } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useId, useState } from "react";

import { IngotMark } from "@/components/brand/logo";
import { GuideSteps, PackageList } from "@/components/b2c/ui";
import { btn, input } from "@/components/personal/ui";
import { api } from "@/lib/api";
import { b2cApi, type JoinView as Join } from "@/lib/b2c-api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** /join/<code>: the employee's own page. Big text, one main button at a time: join, then open the
 * free Bank of Cyprus salary account (demo: name, phone, consent), then on to the personal Pyxis. */
export function JoinView() {
  const { code } = useParams<{ code: string }>();
  const { t, lang, setLang } = useI18n();
  const el = lang === "el";
  const ids = useId();
  const [page, setPage] = useState<Join | null>(null);
  const [missing, setMissing] = useState(false);
  const [form, setForm] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get<Join>(`/staff/join/${encodeURIComponent(code)}`)
      .then(setPage)
      .catch(() => setMissing(true));
  }, [code]);

  const join = async () => {
    setBusy(true);
    try {
      setPage(await b2cApi.join(code));
    } finally {
      setBusy(false);
    }
  };
  const open = async () => {
    if (name.trim().length < 2 || phone.replace(/\D/g, "").length < 8 || !agree) return setError(t("join.form.bad"));
    setBusy(true);
    setError("");
    try {
      setPage(await b2cApi.openAccount(code, name.trim(), phone.trim()));
      setForm(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const first = page?.suggestions[0];
  const big = "min-h-12 px-5 text-base";
  return (
    <div className="flex min-h-full flex-1 flex-col bg-limestone">
      <main className="mx-auto w-full max-w-lg flex-1 px-4 py-6 sm:py-10">
        <div className="mb-6 flex items-center justify-between gap-3">
          <span className="flex items-center gap-2 text-base font-semibold text-ink">
            <IngotMark className="size-6" stars={false} />
            Pyxis
          </span>
          <button
            type="button"
            onClick={() => setLang(el ? "en" : "el")}
            className="min-h-11 rounded-xl border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
          >
            {t("join.lang")}
          </button>
        </div>

        {missing && (
          <section className="rounded-2xl border border-border bg-card p-6">
            <h1 className="text-2xl font-semibold text-ink">Pyxis</h1>
            <p className="mt-2 text-base text-ink/80">{t("join.notFound")}</p>
          </section>
        )}
        {!missing && !page && <div className="h-96 animate-pulse rounded-2xl bg-muted" aria-busy="true" />}

        {page && (
          <div className="space-y-5">
            <section className="rounded-2xl border border-border bg-card p-5 sm:p-6">
              <h1 className="text-3xl font-semibold tracking-tight text-ink">{t("join.hello", { name: page.first_name })}</h1>
              <p className="mt-2 text-lg text-ink">{t("join.gift", { employer: el ? page.employer_el : page.employer })}</p>
              <p className="mt-2 text-base text-ink/80">{el ? page.intro_el : page.intro_en}</p>
              {!page.joined ? (
                <button type="button" className={cn(btn.primary, big, "mt-5 w-full sm:w-auto")} disabled={busy} onClick={() => void join()}>
                  {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Check aria-hidden className="size-5" />}
                  {t("join.join")}
                </button>
              ) : (
                <p role="status" className="mt-4 flex items-center gap-2 text-base font-semibold text-verdigris-deep">
                  <CircleCheck aria-hidden className="size-5" />
                  {t("join.joined")}
                </p>
              )}
            </section>

            {first && (
              <section aria-labelledby={`${ids}-first`} className="rounded-2xl border border-verdigris/40 bg-accent/50 p-5 sm:p-6" data-testid="join-first-suggestion">
                <p className="flex items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
                  <Sparkles aria-hidden className="size-4" />
                  {t("join.first")}
                </p>
                <h2 id={`${ids}-first`} className="mt-1 flex items-center gap-2 text-xl font-semibold text-ink">
                  <Landmark aria-hidden className="size-6 text-verdigris-deep" />
                  {el ? first.title_el : first.title_en}
                </h2>
                <PackageList pkg={page.package} className="mt-3" />
                {page.account ? (
                  <p role="status" className="mt-4 rounded-xl bg-card p-3 text-base font-medium text-ink" data-testid="join-account-opened">
                    {t("join.opened", { iban: page.account.iban_masked })}
                  </p>
                ) : page.already_at_boc ? (
                  <p className="mt-4 rounded-xl bg-card p-3 text-base text-ink">{t("join.already")}</p>
                ) : form ? (
                  <div className="mt-4 grid gap-3 rounded-xl bg-card p-4" role="group" aria-label={t("join.form.title")}>
                    <h3 className="text-base font-semibold text-ink">{t("join.form.title")}</h3>
                    <label className="grid gap-1">
                      <span className="text-sm font-medium text-ink">{t("join.form.name")}</span>
                      <input className={cn(input, "min-h-12 text-base")} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
                    </label>
                    <label className="grid gap-1">
                      <span className="text-sm font-medium text-ink">{t("join.form.phone")}</span>
                      <input className={cn(input, "min-h-12 text-base")} type="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
                    </label>
                    <label className="flex items-start gap-3 text-sm text-ink">
                      <input type="checkbox" className="mt-0.5 size-5" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
                      {t("join.form.consent")}
                    </label>
                    <p className="text-xs text-muted-foreground">{t("join.form.noId")}</p>
                    <div className="flex flex-wrap gap-2">
                      <button type="button" className={cn(btn.primary, big)} disabled={busy} onClick={() => void open()}>
                        {busy ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Check aria-hidden className="size-5" />}
                        {t("join.form.send")}
                      </button>
                      <button type="button" className={cn(btn.ghost, "min-h-12")} onClick={() => setForm(false)}>
                        {t("checkout.notNow")}
                      </button>
                    </div>
                    {error && (
                      <p role="alert" className="text-sm text-shortfall">
                        {error}
                      </p>
                    )}
                  </div>
                ) : (
                  <button type="button" className={cn(btn.primary, big, "mt-4 w-full sm:w-auto")} onClick={() => setForm(true)}>
                    <Landmark aria-hidden className="size-5" />
                    {t("join.open")}
                  </button>
                )}
              </section>
            )}

            <section className="rounded-2xl border border-border bg-card p-5 sm:p-6">
              <GuideSteps steps={page.steps} title={t("join.steps")} />
              {page.joined && (
                <Link href="/personal" className={cn(btn.secondary, big, "mt-4")}>
                  {t("join.next")}
                  <ArrowRight aria-hidden className="size-5" />
                </Link>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
