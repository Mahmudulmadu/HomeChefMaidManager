"use client";

import { useState, type FormEvent } from "react";
import { Check, ListChecks, Trash2 } from "lucide-react";
import * as api from "@/lib/api";
import type { Assignee, Task, TaskChecklist, TodayTask } from "@/lib/types";
import { useApi, useReloadOnDataChange } from "@/lib/useApi";
import { t } from "@/lib/strings";
import { Button, Card, EmptyState, ErrorState, Field, Loading, Pill, SectionTitle, cx, inputClass } from "@/components/ui";

const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6];

export function daysText(days: number[]): string {
  const sorted = [...days].sort((a, b) => a - b);
  if (sorted.length === 7) return t.tasks.everyDay;
  if (sorted.join() === "0,1,2,3,4") return t.tasks.weekdays;
  const contiguous = sorted.every((d, i) => i === 0 || d === sorted[i - 1] + 1);
  if (contiguous && sorted.length >= 3) return `${t.tasks.dayShort[sorted[0]]}–${t.tasks.dayShort[sorted[sorted.length - 1]]}`;
  return sorted.map((d) => t.tasks.dayShort[d]).join(", ");
}

/** Recurring tasks and event prep tasks have separate ids: the key tells them apart. */
function rowKey(task: TodayTask): string {
  return `${task.event_id ? "event" : "task"}-${task.id}`;
}

function TaskRow({ task, onToggle, busy }: { task: TodayTask; onToggle: (task: TodayTask) => void; busy: boolean }) {
  const id = `today-${rowKey(task)}`;
  const note = task.event_title ? t.events.forEvent(task.event_title) : task.notes;
  return (
    <li className="flex items-start gap-3 py-2.5">
      <input
        id={id}
        type="checkbox"
        checked={task.done}
        disabled={busy}
        onChange={() => onToggle(task)}
        aria-label={t.tasks.markDone(task.title)}
        className="mt-1 h-5 w-5 shrink-0 rounded border-stone-300 accent-brand-600"
      />
      <label htmlFor={id} className="min-w-0 flex-1 cursor-pointer">
        <span className={cx("block font-medium", task.done ? "text-stone-400 line-through" : "text-stone-900")}>
          <span className="mr-2 tabular-nums text-stone-500">{task.time}</span>
          {task.title}
        </span>
        {note ? (
          <span className={cx("block text-sm", task.event_title ? "text-brand-700" : "text-stone-500")}>{note}</span>
        ) : null}
      </label>
      <Pill tone={task.assignee === "staff" ? "brand" : "neutral"}>{task.assignee_label}</Pill>
    </li>
  );
}

function AddTaskForm({ onAdded }: { onAdded: () => void }) {
  const [title, setTitle] = useState("");
  const [time, setTime] = useState("09:00");
  const [assignee, setAssignee] = useState<Assignee>("family");
  const [days, setDays] = useState<number[]>(ALL_DAYS);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggleDay(d: number) {
    setDays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d].sort()));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || days.length === 0) return;
    setSaving(true);
    setError(null);
    try {
      await api.createTask({ title: title.trim(), time, days, assignee, notes: notes.trim() });
      setTitle("");
      setNotes("");
      onAdded();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} aria-labelledby="add-task-title" className="space-y-3 rounded-xl bg-stone-50 p-4">
      <h3 id="add-task-title" className="font-semibold text-stone-900">
        {t.tasks.add}
      </h3>
      <Field label={t.tasks.taskTitle} htmlFor="task-title">
        <input id="task-title" className={inputClass} value={title} maxLength={80} required
          placeholder={t.tasks.titlePlaceholder} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={t.tasks.time} htmlFor="task-time">
          <input id="task-time" type="time" className={inputClass} value={time} required onChange={(e) => setTime(e.target.value)} />
        </Field>
        <Field label={t.tasks.who} htmlFor="task-who" help={assignee === "staff" ? t.tasks.dayOffHelp : undefined}>
          <select id="task-who" className={inputClass} value={assignee} onChange={(e) => setAssignee(e.target.value as Assignee)}>
            <option value="family">{t.tasks.family}</option>
            <option value="staff">{t.tasks.staff}</option>
          </select>
        </Field>
      </div>
      <fieldset>
        <legend className="block text-sm font-medium text-stone-700">{t.tasks.days}</legend>
        <div className="mt-1 flex flex-wrap gap-1.5">
          {ALL_DAYS.map((d) => (
            <button key={d} type="button" aria-pressed={days.includes(d)} onClick={() => toggleDay(d)}
              className={cx("min-h-9 min-w-11 rounded-lg border px-2 text-sm font-medium",
                days.includes(d) ? "border-brand-600 bg-brand-600 text-white" : "border-stone-300 bg-white text-stone-700 hover:bg-stone-100")}>
              {t.tasks.dayShort[d]}
            </button>
          ))}
        </div>
      </fieldset>
      <Field label={t.tasks.notes} htmlFor="task-notes">
        <input id="task-notes" className={inputClass} value={notes} maxLength={300} onChange={(e) => setNotes(e.target.value)} />
      </Field>
      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <Button type="submit" busy={saving} disabled={saving || !title.trim() || days.length === 0}>
        {t.tasks.addButton}
      </Button>
    </form>
  );
}

function ManageTasks({ onChanged }: { onChanged: () => void }) {
  const all = useApi(api.listTasks);
  const [error, setError] = useState<string | null>(null);

  async function remove(task: Task) {
    if (!window.confirm(t.tasks.removeConfirm(task.title))) return;
    setError(null);
    try {
      await api.deleteTask(task.id);
      all.reload();
      onChanged();
    } catch (err) {
      setError(api.errorText(err));
    }
  }

  return (
    <div className="mt-4 space-y-4 border-t border-stone-100 pt-4">
      <h3 className="font-semibold text-stone-900">{t.tasks.all}</h3>
      {all.loading && !all.data ? <Loading /> : null}
      {all.error ? <ErrorState message={all.error} onRetry={all.reload} /> : null}
      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}
      {all.data && all.data.length === 0 ? <EmptyState>{t.tasks.allEmpty}</EmptyState> : null}
      {all.data && all.data.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {all.data.map((task) => (
            <li key={task.id} className="flex items-center justify-between gap-3 py-2">
              <span className="min-w-0">
                <span className="block font-medium text-stone-900">
                  <span className="mr-2 tabular-nums text-stone-500">{task.time}</span>
                  {task.title}
                </span>
                <span className="block text-sm text-stone-500">
                  {daysText(task.days)} · {task.assignee_label}
                </span>
              </span>
              <Button variant="danger" size="sm" aria-label={t.tasks.remove(task.title)} onClick={() => remove(task)}>
                <Trash2 className="h-4 w-4" aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      <AddTaskForm
        onAdded={() => {
          all.reload();
          onChanged();
        }}
      />
    </div>
  );
}

export function TasksCard() {
  const { data, error, loading, reload, setData } = useApi(api.getTaskChecklist);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [toggleError, setToggleError] = useState<string | null>(null);
  const [managing, setManaging] = useState(false);
  useReloadOnDataChange(reload);

  async function toggle(task: TodayTask) {
    if (!data) return;
    const done = !task.done;
    const key = rowKey(task);
    const apply = (value: boolean) =>
      setData((prev: TaskChecklist | undefined) => {
        if (!prev) return prev;
        const tasks = prev.tasks.map((x) => (rowKey(x) === key ? { ...x, done: value } : x));
        return { ...prev, tasks, done_count: tasks.filter((x) => x.done).length };
      });
    apply(done);
    setBusyKey(key);
    setToggleError(null);
    try {
      if (task.event_id) {
        await api.setEventTaskDone(task.id, done);
        api.notifyDataChanged(); // the event's prep progress on the calendar card
      } else {
        await api.setTaskDone(task.id, data.date, done);
      }
    } catch (err) {
      apply(!done);
      setToggleError(api.errorText(err));
    } finally {
      setBusyKey(null);
    }
  }

  return (
    <Card aria-labelledby="tasks-title">
      <SectionTitle
        id="tasks-title"
        action={
          <Button variant="ghost" size="sm" aria-expanded={managing} onClick={() => setManaging((m) => !m)}>
            {managing ? t.tasks.close : t.tasks.manage}
          </Button>
        }
      >
        <span className="flex items-center gap-2">
          <ListChecks className="h-5 w-5 text-brand-600" aria-hidden />
          {t.tasks.title}
          {data && data.total > 0 ? (
            <Pill tone={data.done_count === data.total ? "good" : "neutral"}>
              {data.done_count === data.total ? <Check className="mr-1 h-3 w-3" aria-hidden /> : null}
              {t.tasks.progress(data.done_count, data.total)}
            </Pill>
          ) : null}
        </span>
      </SectionTitle>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {toggleError ? (
        <p role="alert" className="mb-2 text-sm text-red-700">
          {toggleError}
        </p>
      ) : null}
      {data && data.total === 0 ? <EmptyState>{t.tasks.empty}</EmptyState> : null}
      {data && data.total > 0 ? (
        <ul className="divide-y divide-stone-100">
          {data.tasks.map((task) => (
            <TaskRow key={rowKey(task)} task={task} onToggle={toggle} busy={busyKey === rowKey(task)} />
          ))}
        </ul>
      ) : null}
      {managing ? <ManageTasks onChanged={reload} /> : null}
    </Card>
  );
}
