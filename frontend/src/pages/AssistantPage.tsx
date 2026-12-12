import { useMutation } from "@tanstack/react-query";
import {
  ArrowRight,
  Bot,
  ChevronDown,
  LoaderCircle,
  MessageSquareText,
  SendHorizontal,
  Sun,
  User,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { Badge, BasisBadge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { NoteList } from "../components/ui/Notice";
import { PageHeader } from "../components/ui/PageHeader";
import { ErrorState } from "../components/ui/States";
import { useMeta } from "../hooks/queries";
import { useMarket } from "../hooks/useMarket";
import { api } from "../services/api";
import type { AssistantAnswer } from "../types/api";

interface Turn {
  id: number;
  question: string;
  market: string;
  status: "pending" | "done" | "error";
  answer?: AssistantAnswer;
  error?: unknown;
}

const MAX_LENGTH = 1000;

interface ExampleQuestion {
  text: string;
  note?: string;
  lang?: string;
}

interface ExampleGroup {
  title: string;
  icon: LucideIcon;
  iconClass: string;
  questions: ExampleQuestion[];
}

/**
 * Example questions: four in Macedonian, then one in English. Each one is answered from facts the
 * backend computes for its topic (backend/tests/test_agent.py checks the routing and the answer
 * language); none asks for something the data cannot show.
 */
const EXAMPLE_GROUPS: ExampleGroup[] = [
  {
    title: "Solar plants",
    icon: Sun,
    iconClass: "bg-amber-400/15 text-amber-300",
    questions: [
      {
        text: "Колкаво беше производството на соларните централи во последниот период?",
        note: "Macedonian: how much did the solar plants produce recently?",
        lang: "mk",
      },
      {
        text: "Колкава беше проценетата пазарна вредност на произведената соларна енергија?",
        note: "Macedonian: what was the estimated market value of the solar output?",
        lang: "mk",
      },
    ],
  },
  {
    title: "Electricity market",
    icon: Zap,
    iconClass: "bg-teal-400/15 text-teal-300",
    questions: [
      {
        text: "Дали имаше невообичаени скокови на цените на електричната енергија?",
        note: "Macedonian: were there any unusual price spikes?",
        lang: "mk",
      },
      {
        text: "Како се споредуваат цените на електричната енергија во Северна Македонија со соседните земји?",
        note: "Macedonian: how do North Macedonia's prices compare with its neighbours?",
        lang: "mk",
      },
      { text: "What does the price forecast say for the next days?" },
    ],
  },
];

function ExampleButton({
  question,
  onAsk,
  disabled,
}: {
  question: ExampleQuestion;
  onAsk: (question: string) => void;
  disabled: boolean;
}) {
  return (
    <button
      type="button"
      onClick={() => onAsk(question.text)}
      disabled={disabled}
      className="group flex w-full items-start gap-2 rounded-lg border border-ink-700 bg-ink-900/60 px-3 py-2 text-left transition-colors hover:border-teal-400/50 hover:bg-ink-900 disabled:cursor-not-allowed disabled:opacity-50"
    >
      <span className="min-w-0 flex-1">
        <span lang={question.lang} className="block text-sm text-slate-200 group-hover:text-teal-100">
          {question.text}
        </span>
        {question.note && <span className="mt-0.5 block text-[11px] text-slate-500">{question.note}</span>}
      </span>
      <ArrowRight
        className="mt-0.5 size-3.5 shrink-0 text-slate-500 transition-colors group-hover:text-teal-300"
        aria-hidden
      />
    </button>
  );
}

/** "Try asking": example questions grouped by topic; a click sends the question. */
function ExampleQuestions({
  groups,
  onAsk,
  disabled,
  columns,
}: {
  groups: ExampleGroup[];
  onAsk: (question: string) => void;
  disabled: boolean;
  columns: boolean;
}) {
  return (
    <div className={columns ? "grid gap-5 md:grid-cols-2" : "space-y-4"}>
      {groups.map((group) => (
        <section key={group.title} aria-label={group.title} className="space-y-2">
          <h3 className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
            <span className={`flex size-6 items-center justify-center rounded-full ${group.iconClass}`}>
              <group.icon className="size-3.5" aria-hidden />
            </span>
            {group.title}
          </h3>
          <ul className="space-y-2">
            {group.questions.map((q) => (
              <li key={q.text}>
                <ExampleButton question={q} onAsk={onAsk} disabled={disabled} />
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

/** Plain-text answers: paragraphs and "-" bullet lists. Rendered as text, never as HTML. */
function AnswerText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];
  let paragraph: string[] = [];
  const flush = () => {
    if (paragraph.length) {
      blocks.push(<p key={`p${blocks.length}`}>{paragraph.join(" ")}</p>);
      paragraph = [];
    }
    if (bullets.length) {
      blocks.push(
        <ul key={`u${blocks.length}`} className="list-disc space-y-1 pl-5">
          {bullets.map((b, i) => (
            <li key={i}>{b}</li>
          ))}
        </ul>,
      );
      bullets = [];
    }
  };
  for (const raw of text.replace(/\*\*/g, "").split("\n")) {
    const line = raw.trim();
    if (!line) {
      flush();
    } else if (/^[-•*]\s+/.test(line)) {
      if (paragraph.length) flush();
      bullets.push(line.replace(/^[-•*]\s+/, ""));
    } else {
      if (bullets.length) flush();
      paragraph.push(line);
    }
  }
  flush();
  return <div className="space-y-2 text-sm leading-relaxed text-slate-200">{blocks}</div>;
}

function AnswerCard({ answer, onAsk }: { answer: AssistantAnswer; onAsk: (question: string) => void }) {
  const [showFacts, setShowFacts] = useState(false);
  return (
    <div className="min-w-0 flex-1 space-y-3 rounded-xl border border-ink-700 bg-ink-850 px-4 py-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={answer.mode === "llm" ? "teal" : "neutral"}>
          {answer.mode === "llm" ? `Phrased by ${answer.model ?? "the language model"}` : "Deterministic answer"}
        </Badge>
        <Badge tone="neutral">Market: {answer.market}</Badge>
        <Badge tone="neutral">Topic: {answer.intent}</Badge>
      </div>
      <AnswerText text={answer.answer} />

      {answer.facts.length > 0 && (
        <div>
          <button
            type="button"
            onClick={() => setShowFacts((v) => !v)}
            aria-expanded={showFacts}
            className="inline-flex items-center gap-1 text-xs font-medium text-teal-300 hover:text-teal-200"
          >
            <ChevronDown className={`size-3.5 transition-transform ${showFacts ? "rotate-180" : ""}`} aria-hidden />
            {showFacts ? "Hide" : "Show"} the {answer.facts.length} backend facts this answer is based on
          </button>
          {showFacts && (
            <div className="mt-2 overflow-x-auto rounded-lg border border-ink-700">
              <table className="w-full text-xs">
                <caption className="sr-only">Facts used for the answer</caption>
                <thead className="bg-ink-900 text-slate-400">
                  <tr>
                    <th scope="col" className="px-3 py-1.5 text-left font-semibold">Fact</th>
                    <th scope="col" className="px-3 py-1.5 text-left font-semibold">Value</th>
                    <th scope="col" className="px-3 py-1.5 text-left font-semibold">Basis</th>
                    <th scope="col" className="px-3 py-1.5 text-left font-semibold">Computed by</th>
                  </tr>
                </thead>
                <tbody>
                  {answer.facts.map((fact) => (
                    <tr key={`${fact.label}-${fact.value}`} className="border-t border-ink-700/60 align-top">
                      <td className="px-3 py-1.5 text-slate-300">{fact.label}</td>
                      <td className="px-3 py-1.5 text-slate-100 tabular-nums">{fact.value}</td>
                      <td className="px-3 py-1.5">
                        <BasisBadge basis={fact.basis} />
                      </td>
                      <td className="px-3 py-1.5 font-mono text-[11px] text-slate-400">{fact.source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {answer.limitations.length > 0 && (
        <details className="group text-xs text-slate-400">
          <summary className="cursor-pointer select-none font-medium text-slate-400 hover:text-slate-200">
            Limitations ({answer.limitations.length})
          </summary>
          <div className="mt-2">
            <NoteList items={answer.limitations} />
          </div>
        </details>
      )}

      {answer.suggestions.length > 0 && (
        <div className="flex flex-wrap gap-2 border-t border-ink-700/60 pt-3">
          {answer.suggestions.map((s) => (
            <SuggestionChip key={s} onClick={() => onAsk(s)}>
              {s}
            </SuggestionChip>
          ))}
        </div>
      )}
    </div>
  );
}

function SuggestionChip({ children, onClick, disabled }: { children: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="rounded-full border border-ink-600 bg-ink-900 px-3 py-1 text-xs text-slate-300 transition-colors hover:border-teal-400/50 hover:text-teal-200 disabled:opacity-50"
    >
      {children}
    </button>
  );
}

function Avatar({ kind }: { kind: "user" | "bot" }) {
  const Icon = kind === "user" ? User : Bot;
  return (
    <div
      className={`flex size-8 shrink-0 items-center justify-center rounded-full ${
        kind === "user" ? "bg-ink-700 text-slate-300" : "bg-teal-400/15 text-teal-300"
      }`}
      aria-hidden
    >
      <Icon className="size-4" />
    </div>
  );
}

export default function AssistantPage() {
  const { market, info } = useMarket();
  const meta = useMeta();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const nextId = useRef(1);
  const endRef = useRef<HTMLDivElement>(null);

  const ask = useMutation({
    mutationFn: ({ question, market: m }: { id: number; question: string; market: string }) =>
      api.ask({ question, market: m }),
    onSuccess: (answer, { id }) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, status: "done", answer } : t))),
    onError: (error, { id }) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, status: "error", error } : t))),
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  const busy = ask.isPending;
  const submit = (question: string) => {
    const q = question.trim();
    if (q.length < 3 || busy) return;
    const id = nextId.current++;
    setTurns((all) => [...all, { id, question: q, market, status: "pending" }]);
    setDraft("");
    ask.mutate({ id, question: q, market });
  };
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(draft);
  };

  const llm = meta.data?.llm_configured;

  return (
    <>
      <PageHeader
        title="AI Energy Assistant"
        description="Ask about prices, patterns, unusual events, the forecast, solar production or the data itself. Answers are built from the backend's calculated results; the language model only phrases them."
        meta={
          <>
            <Badge tone={llm ? "teal" : "neutral"}>
              {meta.isLoading
                ? "Checking AI mode…"
                : llm
                  ? `Language model: ${meta.data?.llm_model ?? "configured"}`
                  : "Deterministic mode (no language model configured)"}
            </Badge>
            {info && <Badge tone="neutral">Default market: {info.label}</Badge>}
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <Card className="flex min-h-[520px] flex-col">
          <div className="flex-1 space-y-5 px-5 py-5" aria-live="polite">
            {turns.length === 0 && (
              <div className="space-y-5 py-2">
                <div className="flex items-start gap-3">
                  <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-teal-400/15 text-teal-300">
                    <MessageSquareText className="size-5" aria-hidden />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-slate-100">Try asking</h2>
                    <p className="mt-0.5 max-w-2xl text-sm text-slate-400">
                      Click a question to send it, or type your own below. The numbers in every answer come from the
                      backend's calculations on the historical data. Questions that name no market use{" "}
                      {info?.label ?? "the selected market"}.
                    </p>
                  </div>
                </div>
                <ExampleQuestions groups={EXAMPLE_GROUPS} onAsk={submit} disabled={busy} columns />
              </div>
            )}
            {turns.map((turn) => (
              <div key={turn.id} className="space-y-3">
                <div className="flex items-start justify-end gap-3">
                  <p className="max-w-[80%] rounded-xl bg-ink-700 px-4 py-2.5 text-sm text-slate-100">{turn.question}</p>
                  <Avatar kind="user" />
                </div>
                <div className="flex items-start gap-3">
                  <Avatar kind="bot" />
                  {turn.status === "pending" && (
                    <p className="inline-flex items-center gap-2 py-1.5 text-sm text-slate-400" role="status">
                      <LoaderCircle className="size-4 animate-spin" aria-hidden />
                      Collecting the numbers{llm ? " and phrasing the answer" : ""}…
                    </p>
                  )}
                  {turn.status === "error" && (
                    <div className="min-w-0 flex-1 rounded-xl border border-ink-700 bg-ink-850">
                      <ErrorState error={turn.error} onRetry={() => submit(turn.question)} />
                    </div>
                  )}
                  {turn.status === "done" && turn.answer && <AnswerCard answer={turn.answer} onAsk={submit} />}
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>
          <form onSubmit={onSubmit} className="border-t border-ink-700 p-4">
            <label htmlFor="question" className="sr-only">
              Your question
            </label>
            <div className="flex items-end gap-2">
              <textarea
                id="question"
                rows={2}
                maxLength={MAX_LENGTH}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    submit(draft);
                  }
                }}
                placeholder="e.g. When was electricity cheapest last month?"
                className="min-h-[44px] flex-1 resize-none rounded-lg border border-ink-600 bg-ink-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-teal-400/60 focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy || draft.trim().length < 3}
                className="inline-flex h-[44px] items-center gap-1.5 rounded-lg bg-teal-500 px-4 text-sm font-semibold text-ink-950 transition-colors hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <SendHorizontal className="size-4" aria-hidden />
                Ask
              </button>
            </div>
            <p className="mt-2 text-[11px] text-slate-500">
              Enter to send · Shift+Enter for a new line · Questions and answers are not stored.
            </p>
          </form>
        </Card>

        <div className="space-y-6">
          {turns.length > 0 && (
            <Card>
              <CardHeader title="Try asking" subtitle="Example questions; a click sends one" />
              <CardBody>
                <ExampleQuestions groups={EXAMPLE_GROUPS} onAsk={submit} disabled={busy} columns={false} />
              </CardBody>
            </Card>
          )}
          <Card>
            <CardHeader title="How answers are grounded" />
            <CardBody>
              <NoteList
                items={[
                  "The backend classifies the question, then computes the relevant facts from the FINKI data: prices, patterns, unusual events, the forecast, solar yields.",
                  llm
                    ? "The language model receives only those facts and is instructed to use no other numbers."
                    : "Without a language model the answer is composed directly from those facts.",
                  "Each answer lists its facts with their basis: measured, calculated or estimated.",
                  "All data is historical. An unusual price is not necessarily a problem.",
                ]}
              />
            </CardBody>
          </Card>
        </div>
      </div>
    </>
  );
}
