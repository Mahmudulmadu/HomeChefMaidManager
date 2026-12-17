"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, ChefHat, Loader2, Network, RotateCcw, Send, Sparkles, XCircle } from "lucide-react";
import * as api from "@/lib/api";
import type { ApprovalCard as Card, ChatMessage } from "@/lib/types";
import { t } from "@/lib/strings";
import { ApprovalCard } from "./ApprovalCard";
import { Button, Loading, cx } from "./ui";

const CONVERSATION_KEY = "homechef.chat.conversation_id";
const MAX_LEN = 2000;

function readConversationId(): number | null {
  try {
    const raw = window.localStorage.getItem(CONVERSATION_KEY);
    const n = raw ? Number(raw) : NaN;
    return Number.isInteger(n) && n > 0 ? n : null;
  } catch {
    return null;
  }
}

function writeConversationId(id: number | null) {
  try {
    if (id) window.localStorage.setItem(CONVERSATION_KEY, String(id));
    else window.localStorage.removeItem(CONVERSATION_KEY);
  } catch {
    // Storage may be blocked; the chat still works for this visit.
  }
}

interface Failed {
  text: string;
  error: string;
}

/** Employer chat: messages, suggestion chips, inline approval cards and errors. */
export function Chat() {
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [failed, setFailed] = useState<Failed | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Restore the last conversation of this browser.
  useEffect(() => {
    let active = true;
    const id = readConversationId();
    const load = id ? api.getConversation(id).catch(() => null) : Promise.resolve(null);
    load.then((conv) => {
      if (!active) return;
      if (conv) {
        setConversationId(conv.conversation_id);
        setMessages(conv.messages);
      } else if (id) {
        writeConversationId(null);
      }
      setLoadingHistory(false);
      // A link such as /chat/?ask=Plan%20Sam's%20birthday%20dinner fills the box; the person still sends it.
      const ask = new URLSearchParams(window.location.search).get("ask");
      if (ask) {
        setInput(ask.slice(0, MAX_LEN));
        window.history.replaceState(null, "", window.location.pathname);
        inputRef.current?.focus();
      }
    });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, sending, failed]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || sending) return;
    if (message.length > MAX_LEN) {
      setFailed({ text: message, error: t.chat.tooLong });
      return;
    }
    setFailed(null);
    setSending(true);
    setInput("");
    const optimistic: ChatMessage = { id: -Date.now(), role: "user", text: message, cards: [], agents: [], created_at: new Date().toISOString() };
    setMessages((m) => [...m, optimistic]);
    try {
      const reply = await api.sendChat(conversationId, message);
      setConversationId(reply.conversation_id);
      writeConversationId(reply.conversation_id);
      setMessages((m) => [...m, reply.message]);
    } catch (err) {
      setMessages((m) => m.filter((x) => x.id !== optimistic.id));
      setFailed({ text: message, error: api.errorText(err) });
      setInput(message);
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }

  function newChat() {
    writeConversationId(null);
    setConversationId(null);
    setMessages([]);
    setFailed(null);
  }

  function updateCard(card: Card) {
    setMessages((ms) => ms.map((m) => ({ ...m, cards: m.cards.map((c) => (c.id === card.id ? card : c)) })));
  }

  return (
    <div className="flex flex-col">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-stone-900">{t.chat.title}</h1>
          <p className="mt-1 text-stone-600">{t.chat.intro}</p>
        </div>
        {messages.length > 0 ? (
          <Button variant="secondary" size="sm" onClick={newChat} disabled={sending}>
            <RotateCcw className="h-4 w-4" aria-hidden />
            {t.chat.newChat}
          </Button>
        ) : null}
      </div>

      <div aria-live="polite" aria-busy={sending} className="space-y-4 pb-4">
        {loadingHistory ? <Loading /> : null}
        {!loadingHistory && messages.length === 0 && !failed ? (
          <div className="rounded-2xl border border-dashed border-brand-200 bg-brand-50/60 p-5 text-brand-900">
            <p className="flex items-center gap-2 font-medium">
              <Sparkles className="h-5 w-5" aria-hidden />
              Try one of the suggestions below to start.
            </p>
          </div>
        ) : null}
        {messages.map((m) => (
          <div key={m.id} className={cx("flex flex-col gap-3", m.role === "user" ? "items-end" : "items-start")}>
            <div
              className={cx(
                "max-w-[85%] rounded-2xl px-4 py-3",
                m.role === "user" ? "rounded-br-md bg-brand-600 text-white" : "rounded-bl-md border border-stone-200 bg-white text-stone-800",
              )}
            >
              <p className={cx("mb-1 flex items-center gap-1 text-xs font-medium", m.role === "user" ? "text-brand-100" : "text-brand-700")}>
                {m.role === "assistant" ? <ChefHat className="h-3.5 w-3.5" aria-hidden /> : null}
                {m.role === "user" ? t.chat.you : t.chat.assistant}
              </p>
              <p className="whitespace-pre-wrap">{m.text}</p>
              {m.role === "assistant" && m.agents?.length ? (
                <p className="mt-2 flex flex-wrap items-center gap-1 border-t border-stone-100 pt-2 text-xs text-stone-500">
                  <Network className="h-3.5 w-3.5" aria-hidden />
                  <span>{t.chat.handledBy}</span>
                  {m.agents.map((a, i) => (
                    <span key={`${a.key}-${i}`} className="font-medium text-stone-700">
                      {i > 0 ? <span aria-hidden className="text-stone-400">{"→ "}</span> : null}
                      {a.label}
                    </span>
                  ))}
                </p>
              ) : null}
              {m.role === "assistant" && m.steps?.length ? (
                <details className="mt-1 text-xs text-stone-500">
                  <summary className="cursor-pointer select-none py-1 font-medium text-brand-700 hover:text-brand-800">
                    {t.chat.showSteps(m.steps.length)}
                  </summary>
                  <ol className="mt-1 space-y-1 border-l-2 border-stone-100 pl-3">
                    {m.steps.map((s, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        {s.ok ? (
                          <CheckCircle2 className="mt-px h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden />
                        ) : (
                          <XCircle className="mt-px h-3.5 w-3.5 shrink-0 text-red-600" aria-hidden />
                        )}
                        <span>
                          <span className="font-medium text-stone-700">{s.agent}:</span> {s.action}
                          {s.ok ? null : <span className="text-red-700"> ({t.chat.stepNotDone})</span>}
                        </span>
                      </li>
                    ))}
                  </ol>
                </details>
              ) : null}
            </div>
            {m.cards.length > 0 ? (
              <div className="w-full space-y-3">
                {m.cards.map((c) => (
                  <ApprovalCard key={c.id} card={c} onDecided={updateCard} />
                ))}
              </div>
            ) : null}
          </div>
        ))}
        {sending ? (
          <div className="flex items-start">
            <p role="status" className="flex items-center gap-2 rounded-2xl rounded-bl-md border border-stone-200 bg-white px-4 py-3 text-stone-600">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              {t.chat.thinking}
            </p>
          </div>
        ) : null}
        {failed ? (
          <div role="alert" className="flex flex-col gap-2 rounded-2xl border border-red-200 bg-red-50 p-3 text-red-800">
            <p className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
              <span>
                <span className="font-medium">{t.chat.failed}</span> {failed.error}
              </span>
            </p>
            <div>
              <Button variant="secondary" size="sm" onClick={() => send(failed.text)} disabled={sending}>
                {t.common.retry}
              </Button>
            </div>
          </div>
        ) : null}
        <div ref={endRef} />
      </div>

      <div className="sticky bottom-16 -mx-4 border-t border-stone-200 bg-[#faf7f2]/95 px-4 pb-3 pt-3 backdrop-blur md:bottom-0 md:mx-0 md:px-0">
        <div role="group" aria-label={t.chat.suggestionsLabel} className="-mx-1 mb-3 flex gap-2 overflow-x-auto px-1 pb-1">
          {t.chat.suggestions.map((s) => (
            <button
              key={s}
              type="button"
              disabled={sending}
              onClick={() => send(s)}
              className="shrink-0 rounded-full border border-brand-200 bg-white px-3 py-1.5 text-sm text-brand-800 hover:bg-brand-50 disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
        <form onSubmit={onSubmit} className="flex items-end gap-2">
          <label htmlFor="chat-input" className="sr-only">
            {t.chat.inputLabel}
          </label>
          <textarea
            ref={inputRef}
            id="chat-input"
            rows={1}
            maxLength={MAX_LEN}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send(input);
              }
            }}
            placeholder={t.chat.placeholder}
            className="max-h-40 min-h-11 flex-1 resize-none rounded-xl border border-stone-300 bg-white px-3 py-2.5 text-stone-900 placeholder:text-stone-400"
          />
          <Button type="submit" disabled={sending || !input.trim()} aria-label={t.chat.send}>
            <Send className="h-5 w-5" aria-hidden />
          </Button>
        </form>
      </div>
    </div>
  );
}
