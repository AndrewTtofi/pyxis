"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { el } from "@/lib/messages/el";
import { en, type Messages } from "@/lib/messages/en";

export type Lang = "en" | "el";
const dictionaries: Record<Lang, Messages> = { en, el };
const STORAGE_KEY = "pyxis.lang";

type Ctx = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: keyof Messages, vars?: Record<string, string | number>) => string;
  locale: string;
};

const I18nContext = createContext<Ctx | null>(null);

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- restore saved preference once
    if (saved === "el" || saved === "en") setLangState(saved);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    window.localStorage.setItem(STORAGE_KEY, next);
    setLangState(next);
  }, []);

  const value = useMemo(() => makeCtx(lang, setLang), [lang, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

function makeCtx(lang: Lang, setLang: (lang: Lang) => void): Ctx {
  const dict = dictionaries[lang];
  return {
    lang,
    setLang,
    locale: lang === "el" ? "el-CY" : "en-CY",
    t: (key, vars) => {
      let text: string = dict[key] ?? en[key] ?? String(key);
      for (const [k, v] of Object.entries(vars ?? {})) text = text.replaceAll(`{${k}}`, String(v));
      return text;
    },
  };
}

/** Render a subtree in another language (e.g. an assistant answer to a Greek question in the English app). */
export function LangScope({ lang, children }: { lang: Lang | undefined; children: React.ReactNode }) {
  const parent = useI18n();
  const value = useMemo(() => makeCtx(lang ?? parent.lang, parent.setLang), [lang, parent.lang, parent.setLang]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): Ctx {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}
