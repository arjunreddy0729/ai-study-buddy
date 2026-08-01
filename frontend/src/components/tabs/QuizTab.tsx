"use client";

import { useState } from "react";
import useSWR from "swr";

import { EmptyState, ErrorNote, Spinner } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { QuizAttempt, QuizQuestion, QuizResult } from "@/lib/types";

const DIFFICULTIES = ["Easy", "Medium", "Hard", "Mixed"];

export function QuizTab({ documentId }: { documentId: number }) {
  const { refreshQuota } = useAuth();
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<QuizResult | null>(null);

  const [count, setCount] = useState(8);
  const [difficulty, setDifficulty] = useState("Medium");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { data: attemptData, mutate: reloadAttempts } = useSWR(["attempts", documentId], () =>
    api.quizAttempts(documentId),
  );
  const attempts: QuizAttempt[] = attemptData ?? [];

  async function generate() {
    setError(null);
    setGenerating(true);
    setResult(null);
    setAnswers({});
    try {
      const quiz = await api.generateQuiz(documentId, count, difficulty);
      setQuestions(quiz.questions);
      await refreshQuota();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not build a quiz.");
    } finally {
      setGenerating(false);
    }
  }

  async function submit() {
    try {
      setResult(await api.submitQuiz(documentId, questions, answers));
      await reloadAttempts();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not score the quiz.");
    }
  }

  const allAnswered = questions.length > 0 && Object.keys(answers).length === questions.length;

  const controls = (
    <div className="flex flex-wrap items-center gap-2">
      <select
        className="field !w-auto"
        value={count}
        onChange={(event) => setCount(Number(event.target.value))}
      >
        {[5, 8, 12, 16].map((value) => (
          <option key={value} value={value}>
            {value} questions
          </option>
        ))}
      </select>
      <select
        className="field !w-auto"
        value={difficulty}
        onChange={(event) => setDifficulty(event.target.value)}
      >
        {DIFFICULTIES.map((value) => (
          <option key={value} value={value}>
            {value}
          </option>
        ))}
      </select>
      <button onClick={generate} disabled={generating} className="btn btn-primary">
        {generating && <Spinner />}
        {questions.length ? "New quiz" : "Generate quiz"}
      </button>
    </div>
  );

  if (questions.length === 0) {
    return (
      <div className="space-y-4">
        <ErrorNote message={error} />
        <EmptyState
          title="Test yourself"
          hint="Questions are written from passages in your own material, each with an explanation you can trace back to the source."
          action={<div className="mt-2">{controls}</div>}
        />
        {attempts.length > 0 && <AttemptHistory attempts={attempts} />}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <ErrorNote message={error} />
      {controls}

      {result && (
        <div className="card-surface flex items-center justify-between p-5">
          <div>
            <p className="text-2xl font-semibold">
              {result.score}
              <span className="text-ink-faint">/{result.total}</span>
            </p>
            <p className="mt-0.5 text-sm text-ink-muted">{result.percentage}% correct</p>
          </div>
          <div
            className={`rounded-xl px-4 py-2 text-sm font-semibold ${
              result.percentage >= 80
                ? "bg-teal/15 text-teal"
                : result.percentage >= 50
                  ? "bg-amber/15 text-amber"
                  : "bg-rose/15 text-rose"
            }`}
          >
            {result.percentage >= 80
              ? "Strong"
              : result.percentage >= 50
                ? "Getting there"
                : "Needs review"}
          </div>
        </div>
      )}

      {questions.map((question, position) => {
        const given = answers[String(position)];
        const correct = given?.trim().toUpperCase().startsWith(question.correct_answer.toUpperCase());

        return (
          <div key={position} className="card-surface p-5">
            <div className="mb-3 flex items-start gap-3">
              <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md bg-surface-raised text-xs font-semibold text-ink-muted">
                {position + 1}
              </span>
              <p className="text-[15px] font-medium leading-relaxed">{question.question}</p>
            </div>

            <div className="space-y-1.5 pl-9">
              {question.options.map((option) => {
                const selected = given === option;
                const isCorrectOption = option
                  .trim()
                  .toUpperCase()
                  .startsWith(question.correct_answer.toUpperCase());

                let tone = "border-border-subtle hover:border-accent/40";
                if (result) {
                  if (isCorrectOption) tone = "border-teal/50 bg-teal/10";
                  else if (selected) tone = "border-rose/50 bg-rose/10";
                } else if (selected) {
                  tone = "border-accent bg-accent/10";
                }

                return (
                  <button
                    key={option}
                    disabled={Boolean(result)}
                    onClick={() =>
                      setAnswers((current) => ({ ...current, [String(position)]: option }))
                    }
                    className={`w-full rounded-lg border px-3.5 py-2.5 text-left text-sm transition-colors disabled:cursor-default ${tone}`}
                  >
                    {option}
                  </button>
                );
              })}
            </div>

            {result && (
              <div className="mt-3 pl-9">
                <p
                  className={`mb-1.5 text-xs font-semibold ${correct ? "text-teal" : "text-rose"}`}
                >
                  {correct ? "Correct" : `Correct answer: ${question.correct_answer}`}
                </p>
                <p className="text-sm leading-relaxed text-ink-muted">
                  {question.explanation}
                </p>
                {question.source_page > 0 && (
                  <p className="mt-1.5 text-xs text-ink-faint">
                    From page {question.source_page}
                  </p>
                )}
              </div>
            )}
          </div>
        );
      })}

      {!result && (
        <button onClick={submit} disabled={!allAnswered} className="btn btn-primary w-full">
          {allAnswered
            ? "Submit answers"
            : `Answer all ${questions.length} questions to submit`}
        </button>
      )}

      {attempts.length > 0 && <AttemptHistory attempts={attempts} />}
    </div>
  );
}

function AttemptHistory({ attempts }: { attempts: QuizAttempt[] }) {
  return (
    <div className="card-surface p-5">
      <h3 className="mb-3 text-sm font-semibold">Past attempts</h3>
      <ul className="space-y-1.5">
        {attempts.slice(0, 8).map((attempt) => {
          const pct = attempt.total ? Math.round((attempt.score / attempt.total) * 100) : 0;
          return (
            <li key={attempt.id} className="flex items-center justify-between text-sm">
              <span className="text-ink-muted">
                {new Date(attempt.created_at).toLocaleString(undefined, {
                  month: "short",
                  day: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
              <span className="font-medium">
                {attempt.score}/{attempt.total}{" "}
                <span className="text-ink-faint">({pct}%)</span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
