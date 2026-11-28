"use client";

import { ArrowUp, Check, Mic, MicOff, RotateCcw, Sparkles, Volume2, VolumeX, X } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ALERTS_REFRESH_EVENT } from "@/components/alerts/types";
import { api } from "@/lib/api";
import {
  type AssistantAction,
  type AssistantReply,
  type ChatMessage,
  type Workspace,
} from "@/lib/assistant-api";
import { formatMoney } from "@/lib/format";
import { LangScope, type Lang, useI18n } from "@/lib/i18n";
import { DATA_CHANGED_EVENT } from "@/lib/use-api";
import { cn } from "@/lib/utils";

import { AssistantCards } from "./cards";

const RECENT_TURNS = 10;

// `lang` is the answer's language (a Greek question gets Greek cards too); older stored turns have none.
type Turn = { role: "user"; content: string } | { role: "assistant"; content: string; reply: AssistantReply; lang?: Lang };

const STORAGE = "pyxis.assistant";
/** Greek letters (basic and extended): the question is in Greek. */
const GREEK = /[\u0370-\u03ff\u1f00-\u1fff]/;

/* ---- Browser speech (free, on-device or browser-provided; no API key) ---------------------- */
type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onend: (() => void) | null;
  onerror: (() => void) | null;
};

function makeRecognition(): Recognition | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition;
  return Ctor ? new Ctor() : null;
}

function speak(text: string, lang: "en" | "el") {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang === "el" ? "el-GR" : "en-GB";
  const voice = window.speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang === "el" ? "el" : "en"));
  if (voice) u.voice = voice;
  window.speechSynthesis.speak(u);
}

// Only these server endpoints may be called from an assistant button (defence in depth, S7.6).
const ALLOWED_ACTIONS: [string, RegExp][] = [
  ["POST", /^\/proposals\/\d+\/approve$/],
  ["POST", /^\/agents\/run$/],
  ["POST", /^\/personal\/suggestions\/[\w-]+\/approve$/],
  ["POST", /^\/personal\/goals$/],
  // Big goals: a home or a car (the person sets it on the tap; the plan and readiness follow)
  ["POST", /^\/personal\/goals\/(big|\d+\/check)$/],
  ["POST", /^\/cashflow\/what-ifs$/],
  ["POST", /^\/offers\/savings\/[\w-]+\/(switch|dismiss)$/],
  ["POST", /^\/financing\/growth\/apply$/],
  ["POST", /^\/city\/[\w/-]+$/],
  ["POST", /^\/jinius\/(suppliers\/[\w-]+\/invite|tenders\/[\w-]+\/award|shop)$/],
  // Bank of Cyprus operations (B1, B2, B4) and Jinius e-invoicing (J1); each runs the funds check
  ["POST", /^\/banking\/(einvoice\/[\w-]+|utilities\/[\w-]+\/pay|payroll\/\d{4}-\d{2}-\d{2})$/],
  ["POST", /^\/personal\/goals\/\d+\/standing-order$/],
  ["POST", /^\/personal\/bills\/[\w-]+\/pay$/],
  // Smart loans: accept a Bank of Cyprus offer (app/loans); applying needs the consent screen
  ["POST", /^\/loans\/applications\/\d+\/accept$/],
  // Jinius sales opportunities (consent to send, take an approved order) and Marketplace purchases
  ["POST", /^\/opportunities\/[\w-]+\/(accept|confirm|dismiss)$/],
  ["POST", /^\/marketplace\/orders$/],
  // Inventory: pay a need from cash (timed by the Payments agent), claim a warranty repair, Jinius quote or order
  ["POST", /^\/inventory\/needs\/[\w-]+\/(pay|claim|tender|order)$/],
  // Funding advisor: accept Pyxis's advice (the Funding agent's proposal, audited) -> a guided plan
  ["POST", /^\/funding\/accept$/],
  // Guided plans: tick the ready step off (audited)
  ["POST", /^\/plans\/\d+\/steps\/[a-z0-9_]+\/complete$/],
];

function isInternalHref(href: string): boolean {
  return /^\/(?![/\\])/.test(href);
}

function isAllowed(method: string, path: string): boolean {
  return ALLOWED_ACTIONS.some(([m, re]) => m === method && re.test(path));
}

/** The money an action moves, so the confirm step shows the amount and not only the label (S7.5). */
function actionAmount(body: unknown): number | null {
  if (!body || typeof body !== "object") return null;
  const b = body as Record<string, unknown>;
  for (const k of ["amount_cents", "target_cents", "monthly_cents"]) {
    if (typeof b[k] === "number") return Math.abs(b[k] as number);
  }
  return null;
}

function ActionButton({ action, onDone }: { action: AssistantAction; onDone: () => void }) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<"idle" | "confirm" | "busy" | "done" | "error">("idle");
  const [error, setError] = useState("");

  if (action.href) {
    // Links only ever go to a page of this app (no other site, no javascript: URL).
    if (!isInternalHref(action.href)) return null;
    return (
      <Link
        href={action.href}
        className="inline-flex min-h-11 items-center rounded-xl border border-border bg-card px-3 text-sm font-semibold text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
      >
        {action.label}
      </Link>
    );
  }

  const run = async () => {
    setState("busy");
    try {
      const method = (action.method ?? "POST").toUpperCase();
      const path = action.path ?? "";
      if (!isAllowed(method, path)) throw new Error(t("assistant.notAllowed"));
      if (method === "DELETE") await api.delete(path);
      else if (method === "PUT") await api.put(path, action.body ?? {});
      else await api.post(path, action.body ?? undefined);
      setState("done");
      onDone();
    } catch (e) {
      setError((e as Error).message);
      setState("error");
    }
  };

  if (state === "done") {
    return (
      <span role="status" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-verdigris-deep">
        <Check aria-hidden className="size-4" />
        {action.done_label ?? t("assistant.done")}
      </span>
    );
  }
  if (state === "confirm") {
    return (
      <div className="w-full rounded-xl border border-border bg-limestone p-3">
        <p className="text-sm text-ink">{t("assistant.confirm")}</p>
        <p className="mt-1 text-sm font-semibold text-ink">{action.label}</p>
        {actionAmount(action.body) !== null && (
          <p className="mt-0.5 text-sm text-ink">
            {t("assistant.amount")}: <span className="font-semibold tabular-nums">{formatMoney(actionAmount(action.body)!, locale)}</span>
          </p>
        )}
        <div className="mt-2 flex gap-2">
          <button type="button" onClick={() => void run()} className="inline-flex min-h-11 items-center rounded-xl bg-ink px-3 text-sm font-semibold text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris">
            {t("assistant.approve")}
          </button>
          <button type="button" onClick={() => setState("idle")} className="inline-flex min-h-11 items-center rounded-xl px-3 text-sm font-medium text-muted-foreground hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris">
            {t("assistant.cancel")}
          </button>
        </div>
      </div>
    );
  }
  return (
    <>
      <button
        type="button"
        disabled={state === "busy"}
        onClick={() => (action.confirm ? setState("confirm") : void run())}
        className="inline-flex min-h-11 items-center rounded-xl bg-ink px-3 text-sm font-semibold text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-50"
      >
        {action.label}
      </button>
      {state === "error" && (
        <p role="alert" className="w-full text-sm text-shortfall">
          {t("assistant.error", { reason: error })}
        </p>
      )}
    </>
  );
}

/**
 * The assistant: a side sheet on desktop, full screen on phones. Type or speak in English or Greek; answers
 * come with figures, charts and buttons that prepare actions, which still need the user's approval.
 */
export function AssistantPanel({ workspace, open, onClose }: { workspace: Workspace; open: boolean; onClose: () => void }) {
  const { t, lang } = useI18n();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [starters, setStarters] = useState<string[]>([]);
  const [listening, setListening] = useState(false);
  const [voiceOut, setVoiceOut] = useState(false);
  // Long conversations show the latest turns; older ones come back on request.
  const [extraTurns, setExtraTurns] = useState(0);
  const listRef = useRef<HTMLOListElement>(null);
  const firstShown = Math.max(0, turns.length - RECENT_TURNS - extraTurns);
  const [noVoice, setNoVoice] = useState(false);
  const recRef = useRef<Recognition | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Restore the conversation for this tab.
  useEffect(() => {
    try {
      const saved = window.sessionStorage.getItem(STORAGE);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restore once
      if (saved) setTurns(JSON.parse(saved) as Turn[]);
    } catch {
      /* ignore broken storage */
    }
  }, []);
  useEffect(() => {
    window.sessionStorage.setItem(STORAGE, JSON.stringify(turns.slice(-30)));
  }, [turns]);

  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    api
      .get<{ suggestions: string[] }>(`/assistant/suggestions?workspace=${workspace}&lang=${lang}`)
      .then((r) => setStarters(r.suggestions))
      .catch(() => setStarters([]));
  }, [open, workspace, lang]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [turns, busy]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const send = useCallback(
    async (text: string) => {
      const content = text.trim().slice(0, 2000);
      if (!content || busy) return;
      setError(undefined);
      const next: Turn[] = [...turns, { role: "user", content }];
      setTurns(next);
      setInput("");
      setBusy(true);
      try {
        const messages: ChatMessage[] = next.slice(-20).map((m) => ({ role: m.role, content: m.content }));
        // Answer in the question's language: a Greek question (typed or spoken) gets a Greek answer
        // even when the app is in English, as on stage.
        const answerLang = GREEK.test(content) ? "el" : lang;
        const reply = await api.post<AssistantReply>("/assistant/chat", {
          messages,
          workspace,
          lang: answerLang,
          page: window.location.pathname,
        });
        setTurns((ts) => [...ts, { role: "assistant", content: reply.reply, reply, lang: answerLang }]);
        if (voiceOut) speak(reply.reply, answerLang);
      } catch (e) {
        setError((e as Error).message);
      }
      setBusy(false);
    },
    [busy, turns, workspace, lang, voiceOut],
  );

  const toggleListen = () => {
    if (listening) {
      recRef.current?.stop();
      return;
    }
    const rec = makeRecognition();
    if (!rec) {
      setNoVoice(true);
      return;
    }
    rec.lang = lang === "el" ? "el-GR" : "en-GB";
    rec.interimResults = true;
    rec.continuous = false;
    let finalText = "";
    rec.onresult = (e) => {
      let text = "";
      for (let i = 0; i < e.results.length; i++) {
        text += e.results[i][0].transcript;
        if (e.results[i].isFinal) finalText = text;
      }
      setInput(text);
    };
    rec.onend = () => {
      setListening(false);
      if (finalText) void send(finalText);
    };
    rec.onerror = () => setListening(false);
    recRef.current = rec;
    setListening(true);
    rec.start();
  };

  const changed = () => {
    window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
    window.dispatchEvent(new Event(ALERTS_REFRESH_EVENT));
  };

  if (!open) return null;

  const last = turns.at(-1);
  const followUps = last?.role === "assistant" ? last.reply.suggestions : turns.length === 0 ? starters : [];

  return (
    <div className="fixed inset-0 z-50 flex justify-end lg:inset-y-0 lg:left-auto lg:w-[28rem]">
      <button type="button" aria-hidden tabIndex={-1} className="fixed inset-0 bg-ink/30 lg:hidden" onClick={onClose} />
      <section
        role="dialog"
        aria-modal="false"
        aria-labelledby="assistant-title"
        className="relative flex h-full w-full flex-col border-l border-border bg-card shadow-2xl"
      >
        <header className="flex items-start justify-between gap-3 bg-ink px-5 pt-4 pb-4 text-white">
          <div className="flex min-w-0 items-start gap-3">
            <span aria-hidden className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-xl bg-sea text-ink">
              <Sparkles className="size-4.5" strokeWidth={2} />
            </span>
            <div className="min-w-0">
              <h2 id="assistant-title" className="text-base font-semibold">
                {t("assistant.title")}
              </h2>
              <p className="text-xs text-white/75">{t("assistant.subtitle")}</p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              aria-pressed={voiceOut}
              title={t("assistant.speak")}
              aria-label={t("assistant.speak")}
              onClick={() => {
                setVoiceOut((v) => !v);
                window.speechSynthesis?.cancel();
              }}
              className="grid size-9 place-items-center rounded-lg text-white/85 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white"
            >
              {voiceOut ? <Volume2 aria-hidden className="size-4.5" /> : <VolumeX aria-hidden className="size-4.5" />}
            </button>
            <button
              type="button"
              title={t("assistant.clear")}
              aria-label={t("assistant.clear")}
              onClick={() => {
                setTurns([]);
                setError(undefined);
              }}
              className="grid size-9 place-items-center rounded-lg text-white/85 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white"
            >
              <RotateCcw aria-hidden className="size-4.5" />
            </button>
            <button
              type="button"
              aria-label={t("assistant.close")}
              onClick={onClose}
              className="grid size-9 place-items-center rounded-lg text-white/85 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-white"
            >
              <X aria-hidden className="size-5" />
            </button>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto px-4 py-4" aria-live="polite">
          {turns.length === 0 && (
            <p className="rounded-2xl bg-limestone px-4 py-3 text-sm text-ink">
              {t("assistant.welcome", { name: t(workspace === "personal" ? "shell.personName" : "shell.businessName").split(" ")[0] })}
            </p>
          )}
          {firstShown > 0 && (
            <button
              type="button"
              className="mx-auto mb-4 flex min-h-11 items-center rounded-full border border-border bg-card px-4 text-sm font-semibold text-ink hover:bg-limestone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris"
              onClick={() => {
                const revealed = Math.min(RECENT_TURNS, firstShown);
                setExtraTurns((n) => n + RECENT_TURNS);
                // Land on the oldest message that just appeared.
                requestAnimationFrame(() => {
                  const el = listRef.current?.children[0] as HTMLElement | undefined;
                  if (!el || revealed === 0) return;
                  el.setAttribute("tabindex", "-1");
                  el.focus();
                });
              }}
            >
              {t("assistant.earlier", { count: firstShown })}
            </button>
          )}
          <ol ref={listRef} className="flex flex-col gap-4">
            {turns.slice(firstShown).map((turn, j) => {
              const i = firstShown + j;
              return turn.role === "user" ? (
                <li key={i} className="flex justify-end">
                  <p className="max-w-[85%] rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-sm break-words text-white">
                    <span className="sr-only">{t("assistant.you")}: </span>
                    {turn.content}
                  </p>
                </li>
              ) : (
                <li key={i} className="flex flex-col gap-2">
                  <p className="max-w-[92%] rounded-2xl rounded-bl-md bg-limestone px-4 py-2.5 text-sm break-words whitespace-pre-line text-ink">
                    {turn.content}
                  </p>
                  <LangScope lang={turn.lang}>
                    <AssistantCards cards={turn.reply.cards} />
                    {turn.reply.actions.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {turn.reply.actions.map((a) => (
                          <ActionButton key={a.id} action={a} onDone={changed} />
                        ))}
                      </div>
                    )}
                  </LangScope>
                  <p className="text-xs text-muted-foreground">
                    {turn.reply.engine === "llm"
                      ? t("assistant.engine.llm", { name: turn.reply.provider_label || "AI" })
                      : t("assistant.engine.rules")}
                  </p>
                </li>
              );
            })}
            {busy && (
              <li className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
                <span className="flex gap-1" aria-hidden>
                  <span className="size-1.5 animate-pulse rounded-full bg-verdigris" />
                  <span className="size-1.5 animate-pulse rounded-full bg-verdigris [animation-delay:150ms]" />
                  <span className="size-1.5 animate-pulse rounded-full bg-verdigris [animation-delay:300ms]" />
                </span>
                {t("assistant.thinking")}
              </li>
            )}
          </ol>
          {error && (
            <div role="alert" className="mt-4 rounded-xl border border-shortfall/30 bg-shortfall-soft p-3 text-sm text-ink">
              {t("assistant.error", { reason: error })}
            </div>
          )}
          <div ref={endRef} />
        </div>

        {followUps.length > 0 && !busy && (
          <div className="flex gap-2 overflow-x-auto px-4 pb-2">
            {followUps.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => void send(s)}
                className="min-h-11 shrink-0 rounded-full border border-border bg-card px-3 text-sm whitespace-nowrap text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-verdigris"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <form
          className="border-t border-border p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
          onSubmit={(e) => {
            e.preventDefault();
            void send(input);
          }}
        >
          {noVoice && <p className="mb-2 text-xs text-muted-foreground">{t("assistant.noVoice")}</p>}
          <div className="flex items-end gap-2 rounded-2xl border border-input bg-card p-1.5 focus-within:outline-2 focus-within:outline-verdigris">
            <button
              type="button"
              onClick={toggleListen}
              aria-pressed={listening}
              aria-label={listening ? t("assistant.listening") : t("assistant.listen")}
              title={listening ? t("assistant.listening") : t("assistant.listen")}
              className={cn(
                "grid size-10 shrink-0 place-items-center rounded-xl transition-colors focus-visible:outline-2 focus-visible:outline-verdigris",
                listening ? "animate-pulse bg-shortfall text-white" : "bg-limestone text-ink hover:bg-muted",
              )}
            >
              {listening ? <MicOff aria-hidden className="size-5" /> : <Mic aria-hidden className="size-5" />}
            </button>
            <label htmlFor="assistant-input" className="sr-only">
              {t("assistant.placeholder")}
            </label>
            <textarea
              id="assistant-input"
              ref={inputRef}
              rows={1}
              value={input}
              maxLength={2000}
              placeholder={t("assistant.placeholder")}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void send(input);
                }
              }}
              className="max-h-32 min-h-11 flex-1 resize-none bg-transparent px-2 py-2.5 text-sm text-ink outline-none placeholder:text-muted-foreground"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              aria-label={t("assistant.send")}
              className="grid size-10 shrink-0 place-items-center rounded-xl bg-ink text-white hover:bg-verdigris-deep focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-verdigris disabled:opacity-40"
            >
              <ArrowUp aria-hidden className="size-5" />
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
