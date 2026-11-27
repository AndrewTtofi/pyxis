"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function BocCallback() {
  const { t } = useI18n();
  const params = useSearchParams();
  const router = useRouter();
  const started = useRef(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const code = params.get("code");
    if (!code) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- one-off validation of the redirect
      setError(t("callback.missingCode"));
      return;
    }
    const state = params.get("state");
    if (state?.includes(".")) {
      // Started from the iOS app: hand the code back to it (the API only vouches for an allow-listed
      // app address tied to a pending consent, so this can't be used as an open redirect).
      api
        .get<{ return_to: string }>(`/bank/return?state=${encodeURIComponent(state)}`)
        .then(({ return_to }) => {
          const back = new URL(return_to);
          for (const k of ["code", "state", "subscription_id"]) {
            const v = params.get(k);
            if (v) back.searchParams.set(k, v);
          }
          window.location.replace(back.toString());
        })
        .catch((e: Error) => setError(t("callback.failed", { reason: e.message })));
      return;
    }
    api
      .post("/bank/callback", {
        code,
        subscription_id: params.get("subscription_id"),
        state: state || null,
      })
      .then(() => router.replace("/"))
      .catch((e: Error) => setError(t("callback.failed", { reason: e.message })));
  }, [params, router, t]);

  return (
    <main className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center px-6 py-20">
      {!error && <p className="text-lg text-ink">{t("callback.working")}</p>}
      {error && (
        <div role="alert" className="space-y-4">
          <p className="text-lg text-ink">{error}</p>
          <Link href="/" className="font-medium text-verdigris-deep underline underline-offset-2">
            {t("callback.back")}
          </Link>
        </div>
      )}
    </main>
  );
}
