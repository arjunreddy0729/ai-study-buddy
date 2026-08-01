"use client";

import { useState } from "react";
import useSWR from "swr";

import { EmptyState, ErrorNote, Spinner } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { StudyPlan } from "@/lib/types";

const TASK_TONES: Record<string, string> = {
  reading: "bg-accent/15 text-accent-soft",
  active_recall: "bg-teal/15 text-teal",
  testing: "bg-amber/15 text-amber",
  review: "bg-accent-soft/15 text-accent-soft",
  break: "bg-surface-raised text-ink-faint",
};

function dateInDays(days: number) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
}

export function PlanTab({ documentId }: { documentId: number }) {
  const { refreshQuota } = useAuth();
  const { data: planData, mutate } = useSWR(["plan", documentId], () =>
    api.getPlan(documentId),
  );
  const plan: StudyPlan | null =
    planData?.plan && Object.keys(planData.plan).length ? planData.plan : null;

  const [examDateOverride, setExamDate] = useState<string | null>(null);
  const examDate = examDateOverride ?? planData?.exam_date ?? dateInDays(7);
  // Read once on mount: calling Date during render is impure and unstable.
  const [earliestExamDate] = useState(() => dateInDays(1));
  const [hours, setHours] = useState(2);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);


  async function generate() {
    setError(null);
    setBusy(true);
    try {
      const response = await api.generatePlan(documentId, examDate, hours);
      await mutate(response, { revalidate: false });
      await refreshQuota();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not build a plan.");
    } finally {
      setBusy(false);
    }
  }

  const controls = (
    <div className="flex flex-wrap items-end gap-3">
      <div>
        <label htmlFor="exam" className="mb-1.5 block text-xs font-medium text-ink-muted">
          Exam date
        </label>
        <input
          id="exam"
          type="date"
          className="field !w-auto"
          value={examDate}
          min={earliestExamDate}
          onChange={(event) => setExamDate(event.target.value)}
        />
      </div>
      <div>
        <label htmlFor="hours" className="mb-1.5 block text-xs font-medium text-ink-muted">
          Hours per day
        </label>
        <select
          id="hours"
          className="field !w-auto"
          value={hours}
          onChange={(event) => setHours(Number(event.target.value))}
        >
          {[1, 2, 3, 4, 6, 8].map((value) => (
            <option key={value} value={value}>
              {value} {value === 1 ? "hour" : "hours"}
            </option>
          ))}
        </select>
      </div>
      <button onClick={generate} disabled={busy} className="btn btn-primary">
        {busy && <Spinner />}
        {plan ? "Rebuild plan" : "Build plan"}
      </button>
    </div>
  );

  if (!plan) {
    return (
      <div className="space-y-4">
        <ErrorNote message={error} />
        <EmptyState
          title="Plan your revision"
          hint="A day-by-day schedule that revisits earlier topics as the exam approaches, built from the topics in your material."
          action={<div className="mt-2">{controls}</div>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <ErrorNote message={error} />
      {controls}

      {plan.overview && (
        <div className="card-surface border-l-2 border-l-accent p-5">
          <p className="text-sm leading-relaxed text-ink-muted">{plan.overview}</p>
        </div>
      )}

      {plan.topics && plan.topics.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {plan.topics.map((topic) => (
            <span
              key={topic}
              className="rounded-lg border border-border-subtle px-3 py-1.5 text-sm text-ink-muted"
            >
              {topic}
            </span>
          ))}
        </div>
      )}

      <div className="space-y-2.5">
        {(plan.days ?? []).map((day, position) => (
          <div key={position} className="card-surface p-5">
            <div className="mb-3 flex items-baseline gap-3">
              <span className="text-xs font-semibold uppercase tracking-wider text-accent-soft">
                Day {day.day ?? position + 1}
              </span>
              <span className="text-[15px] font-medium">{day.focus}</span>
            </div>

            <ul className="space-y-2">
              {(day.tasks ?? []).map((task, taskIndex) => (
                <li key={taskIndex} className="flex items-start gap-3">
                  <span
                    className={`mt-0.5 shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium ${
                      TASK_TONES[task.type] ?? TASK_TONES.break
                    }`}
                  >
                    {task.time}
                  </span>
                  <span className="text-sm leading-relaxed text-ink-muted">
                    {task.activity}
                  </span>
                </li>
              ))}
            </ul>

            {day.tip && (
              <p className="mt-3 border-t border-border-subtle pt-3 text-xs text-ink-faint">
                {day.tip}
              </p>
            )}
          </div>
        ))}
      </div>

      {plan.final_tips && plan.final_tips.length > 0 && (
        <div className="card-surface p-5">
          <h3 className="mb-2.5 text-sm font-semibold">Before the exam</h3>
          <ul className="space-y-1.5">
            {plan.final_tips.map((tip) => (
              <li key={tip} className="flex gap-2 text-sm text-ink-muted">
                <span className="text-teal">·</span>
                {tip}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
