"use client";

import { ArrowLeft, Briefcase, Lock, Wallet } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Logo } from "@/components/brand/logo";
import { LoadError } from "@/components/load-error";
import { Panel } from "@/components/personal/ui";
import { Skeleton } from "@/components/section";
import { useI18n } from "@/lib/i18n";
import { type CommitOptions, ImportError, type ImportPreview, type ImportStatus, type ImportWorkspace, importApi, type Mapping, MAX_UPLOAD_BYTES } from "@/lib/import-api";
import { DATA_CHANGED_EVENT, useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { Dropzone } from "./dropzone";
import { PreviewPanel } from "./preview-panel";
import { StatusPanel } from "./status-panel";

type Failure = { en: string; el: string };

function failure(e: unknown): Failure {
  if (e instanceof ImportError) return { en: e.en, el: e.el };
  const msg = e instanceof Error ? e.message : String(e);
  return { en: msg, el: msg };
}

/**
 * Upload a Bank of Cyprus 1bank export (CSV or OFX): pick the side, drop the file, check the preview,
 * import. Its own light chrome (not AppShell), so it works before any connection and for either side.
 */
export function ImportView() {
  const { t, lang, setLang } = useI18n();
  const router = useRouter();
  const [workspace, setWorkspace] = useState<ImportWorkspace>("business");
  const [file, setFile] = useState<File | null>(null);
  const [reading, setReading] = useState<string | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [committing, setCommitting] = useState(false);
  const [error, setError] = useState<Failure | null>(null);
  const [done, setDone] = useState(false);
  const status = useApi<ImportStatus>("/import/status");

  useEffect(() => {
    const w = new URLSearchParams(window.location.search).get("workspace");
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read the ?workspace= hint once
    if (w === "personal" || w === "business") setWorkspace(w);
  }, []);

  const read = useCallback(
    async (f: File, ws: ImportWorkspace, mapping?: Mapping) => {
      setError(null);
      if (f.size > MAX_UPLOAD_BYTES) {
        setError({ en: "The file is larger than 5 MB.", el: "Το αρχείο είναι μεγαλύτερο από 5 MB." });
        return;
      }
      setFile(f);
      setReading(f.name);
      try {
        setPreview(await importApi.preview(f, ws, mapping));
      } catch (e) {
        setPreview(null);
        setError(failure(e));
      } finally {
        setReading(null);
      }
    },
    [],
  );

  const pickSide = (ws: ImportWorkspace) => {
    setWorkspace(ws);
    if (file && preview) void read(file, ws, preview.mapping); // categories differ per side
  };

  const commit = async (opts: CommitOptions) => {
    if (!file) return;
    setCommitting(true);
    setError(null);
    try {
      await importApi.commit(file, workspace, opts);
      setDone(true);
      window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
      router.push(workspace === "personal" ? "/personal" : "/");
    } catch (e) {
      setError(failure(e));
      setCommitting(false);
    }
  };

  const remove = async (ws: ImportWorkspace) => {
    await importApi.remove(ws);
    await status.refresh();
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
  };

  const reset = () => {
    setFile(null);
    setPreview(null);
    setError(null);
  };

  const sides: { key: ImportWorkspace; icon: typeof Briefcase }[] = [
    { key: "business", icon: Briefcase },
    { key: "personal", icon: Wallet },
  ];

  return (
    <div className="flex min-h-full flex-1 flex-col bg-background">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link href="/" className="rounded focus-visible:outline-2 focus-visible:outline-verdigris" aria-label="Pyxis">
            <Logo />
          </Link>
          <div className="flex items-center gap-1">
            <Link
              href={workspace === "personal" ? "/personal" : "/"}
              className="inline-flex min-h-11 items-center gap-1.5 rounded-lg px-2.5 text-sm font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
            >
              <ArrowLeft aria-hidden className="size-4" />
              {t(workspace === "personal" ? "import.backPersonal" : "import.back")}
            </Link>
            <button
              type="button"
              lang={lang === "en" ? "el" : "en"}
              title={t("lang.switchLabel")}
              onClick={() => setLang(lang === "en" ? "el" : "en")}
              className="inline-flex min-h-11 items-center rounded-lg px-2.5 text-sm font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
            >
              {t("lang.switch")}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-16 sm:px-6">
        <div className="max-w-3xl pt-8 pb-7">
          <h1 className="text-2xl font-semibold tracking-tight text-balance text-ink sm:text-3xl">{t("import.title")}</h1>
          <p className="mt-1.5 text-muted-foreground">{t("import.subtitle")}</p>
        </div>

        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,20rem)]">
          <div className="min-w-0 space-y-6">
            <fieldset>
              <legend className="text-sm font-semibold text-ink">{t("import.side.legend")}</legend>
              <div className="mt-2 grid gap-3 sm:grid-cols-2">
                {sides.map(({ key, icon: Icon }) => (
                  <label
                    key={key}
                    className={cn(
                      "flex min-w-0 cursor-pointer items-start gap-3 rounded-2xl border bg-card p-4 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-verdigris",
                      workspace === key ? "border-verdigris-deep ring-1 ring-verdigris-deep" : "border-border hover:bg-muted",
                    )}
                  >
                    <input
                      type="radio"
                      name="import-side"
                      value={key}
                      checked={workspace === key}
                      onChange={() => pickSide(key)}
                      className="mt-1 accent-verdigris-deep"
                    />
                    <span className="min-w-0">
                      <span className="flex items-center gap-2 font-semibold text-ink">
                        <Icon aria-hidden className="size-4 shrink-0 text-verdigris-deep" />
                        {t(key === "business" ? "import.side.business" : "import.side.personal")}
                      </span>
                      <span className="mt-0.5 block text-sm text-muted-foreground">
                        {t(key === "business" ? "import.side.businessNote" : "import.side.personalNote")}
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>

            {error && (
              <div role="alert" className="rounded-xl border border-shortfall/30 bg-shortfall-soft p-4 text-sm text-ink">
                <p className="font-semibold">{t("import.error.title")}</p>
                <p className="mt-1">{lang === "el" ? error.el : error.en}</p>
              </div>
            )}

            {done ? (
              <p role="status" className="rounded-xl border border-verdigris/30 bg-verdigris/10 p-4 text-sm font-medium text-ink">
                {t("import.done")}
              </p>
            ) : preview && !reading ? (
              <PreviewPanel
                key={`${preview.file_name}-${preview.workspace}-${JSON.stringify(preview.mapping)}`}
                preview={preview}
                busy={committing}
                onRemap={(m) => file && void read(file, workspace, m)}
                onCommit={commit}
                onCancel={reset}
              />
            ) : (
              <Dropzone onFile={(f) => void read(f, workspace)} busyName={reading} />
            )}
          </div>

          <aside className="min-w-0 space-y-6">
            <Panel title={t("import.how.title")}>
              <ol className="list-decimal space-y-1.5 pl-5 text-sm text-ink marker:text-muted-foreground">
                <li>{t("import.how.1")}</li>
                <li>{t("import.how.2")}</li>
                <li>{t("import.how.3")}</li>
              </ol>
            </Panel>
            <Panel title={t("import.privacy.title")}>
              <p className="flex gap-2 text-sm text-ink">
                <Lock aria-hidden className="mt-0.5 size-4 shrink-0 text-verdigris-deep" />
                <span>{t("import.privacy.body")}</span>
              </p>
              <p className="mt-2 text-sm text-muted-foreground">{t("import.privacy.noRun")}</p>
            </Panel>
            {status.error && !status.data ? (
              <LoadError error={status.error} onRetry={status.refresh} />
            ) : status.data ? (
              <StatusPanel status={status.data} onDelete={remove} />
            ) : (
              <Skeleton className="h-40" />
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}
