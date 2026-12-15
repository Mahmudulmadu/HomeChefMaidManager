"use client";

import { useState, type FormEvent } from "react";
import { BookMarked, Pencil, Trash2 } from "lucide-react";
import * as api from "@/lib/api";
import { MEMORY_CATEGORIES, type Memory, type MemoryCategory } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { t } from "@/lib/strings";
import { Button, Card, EmptyState, ErrorState, Field, Loading, Pill, SectionTitle, inputClass } from "@/components/ui";

function CategorySelect({ id, value, onChange }: { id: string; value: MemoryCategory; onChange: (c: MemoryCategory) => void }) {
  return (
    <select id={id} className={inputClass} value={value} onChange={(e) => onChange(e.target.value as MemoryCategory)}>
      {MEMORY_CATEGORIES.map((c) => (
        <option key={c} value={c}>
          {t.memory.categories[c]}
        </option>
      ))}
    </select>
  );
}

function MemoryRow({ memory, onChanged }: { memory: Memory; onChanged: () => void }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(memory.text);
  const [category, setCategory] = useState<MemoryCategory>(memory.category);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.updateMemory(memory.id, { text: text.trim(), category });
      setEditing(false);
      onChanged();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm(t.memory.removeConfirm(memory.text))) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteMemory(memory.id);
      onChanged();
    } catch (err) {
      setError(api.errorText(err));
      setBusy(false);
    }
  }

  if (editing) {
    const textId = `memory-${memory.id}-text`;
    const catId = `memory-${memory.id}-category`;
    return (
      <li className="py-3">
        <form onSubmit={save} className="space-y-2">
          <Field label={t.memory.text} htmlFor={textId}>
            <input id={textId} className={inputClass} value={text} minLength={3} maxLength={160} required onChange={(e) => setText(e.target.value)} />
          </Field>
          <Field label={t.memory.category} htmlFor={catId}>
            <CategorySelect id={catId} value={category} onChange={setCategory} />
          </Field>
          {error ? (
            <p role="alert" className="text-sm text-red-700">
              {error}
            </p>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" size="sm" busy={busy} disabled={busy || text.trim().length < 3}>
              {t.memory.save}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => { setEditing(false); setText(memory.text); setCategory(memory.category); setError(null); }}>
              {t.memory.cancel}
            </Button>
          </div>
        </form>
      </li>
    );
  }

  return (
    <li className="flex items-start justify-between gap-3 py-3">
      <span className="min-w-0">
        <span className="block text-stone-900">{memory.text}</span>
        <span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-stone-500">
          <Pill tone="brand">{t.memory.categories[memory.category] ?? memory.category}</Pill>
          {memory.source === "chat" ? <span>{t.memory.fromChat}</span> : null}
        </span>
        {error ? (
          <span role="alert" className="mt-1 block text-sm text-red-700">
            {error}
          </span>
        ) : null}
      </span>
      <span className="flex shrink-0 gap-2">
        <Button variant="secondary" size="sm" aria-label={t.memory.edit(memory.text)} disabled={busy} onClick={() => setEditing(true)}>
          <Pencil className="h-4 w-4" aria-hidden />
        </Button>
        <Button variant="danger" size="sm" aria-label={t.memory.remove(memory.text)} disabled={busy} onClick={remove}>
          <Trash2 className="h-4 w-4" aria-hidden />
        </Button>
      </span>
    </li>
  );
}

function AddMemory({ onAdded }: { onAdded: () => void }) {
  const [text, setText] = useState("");
  const [category, setCategory] = useState<MemoryCategory>("food");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createMemory(text.trim(), category);
      setText("");
      onAdded();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} aria-labelledby="memory-add-title" className="mt-4 space-y-3 rounded-xl bg-stone-50 p-4">
      <h3 id="memory-add-title" className="font-semibold text-stone-900">
        {t.memory.add}
      </h3>
      <Field label={t.memory.text} htmlFor="memory-new-text" help={t.memory.noSecrets}>
        <input id="memory-new-text" className={inputClass} value={text} minLength={3} maxLength={160} required
          placeholder={t.memory.textPlaceholder} onChange={(e) => setText(e.target.value)} />
      </Field>
      <Field label={t.memory.category} htmlFor="memory-new-category">
        <CategorySelect id="memory-new-category" value={category} onChange={setCategory} />
      </Field>
      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <Button type="submit" busy={busy} disabled={busy || text.trim().length < 3}>
        {t.memory.addButton}
      </Button>
    </form>
  );
}

export function MemoryCard() {
  const { data, error, loading, reload } = useApi(api.listMemories);
  return (
    <Card aria-labelledby="memory-title">
      <SectionTitle id="memory-title">
        <span className="flex items-center gap-2">
          <BookMarked className="h-5 w-5 text-brand-600" aria-hidden />
          {t.memory.title}
        </span>
      </SectionTitle>
      <p className="mb-3 text-sm text-stone-600">{t.memory.intro}</p>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 ? <EmptyState>{t.memory.empty}</EmptyState> : null}
      {data && data.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {data.map((m) => (
            <MemoryRow key={`${m.id}-${m.updated_at}`} memory={m} onChanged={reload} />
          ))}
        </ul>
      ) : null}
      <AddMemory onAdded={reload} />
    </Card>
  );
}
