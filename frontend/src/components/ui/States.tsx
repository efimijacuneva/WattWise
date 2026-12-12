import type { UseQueryResult } from "@tanstack/react-query";
import { CircleX, Inbox, LoaderCircle, RefreshCw, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { ApiError } from "../../services/api";

export function LoadingState({ label = "Loading…", minHeight = 160 }: { label?: string; minHeight?: number }) {
  return (
    <div
      className="flex items-center justify-center gap-2 text-sm text-slate-400"
      style={{ minHeight }}
      role="status"
    >
      <LoaderCircle className="size-4 animate-spin" aria-hidden />
      {label}
    </div>
  );
}

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="flex size-11 items-center justify-center rounded-full bg-ink-800 text-slate-400">
        <Icon className="size-5" aria-hidden />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-slate-100">{title}</h3>
      {description && <div className="mt-1 max-w-md text-sm text-slate-400">{description}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

const MAX_DETAILS = 10;

/** One line per problem: request errors carry a field path. */
function describeDetail(detail: Record<string, unknown>): string {
  const message = typeof detail.message === "string" ? detail.message : JSON.stringify(detail);
  if (Array.isArray(detail.loc)) {
    const field = detail.loc.filter((part) => part !== "body" && part !== "query").join(" → ");
    return field ? `${field}: ${message}` : message;
  }
  return message;
}

/** Explains a failed request. "Not enough data" is shown as guidance rather than a failure. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const apiError = error instanceof ApiError ? error : null;
  const insufficient = apiError?.code === "insufficient_data";
  const title = insufficient
    ? "Not enough data for this analysis"
    : apiError?.code === "network_error"
      ? "The API cannot be reached"
      : "Something went wrong";
  const message =
    apiError?.message ?? (error instanceof Error ? error.message : "An unexpected error occurred.");
  const Icon = insufficient ? TriangleAlert : CircleX;

  return (
    <div className="flex flex-col items-center justify-center px-6 py-10 text-center" role="alert">
      <Icon
        className={`size-6 ${insufficient ? "text-amber-300" : "text-red-400"}`}
        aria-hidden
      />
      <h3 className="mt-2 text-sm font-semibold text-slate-100">{title}</h3>
      <p className="mt-1 max-w-lg text-sm text-slate-400">{message}</p>
      {apiError && apiError.details.length > 0 && (
        <ul className="mt-3 max-w-lg space-y-1 text-left text-xs text-slate-400">
          {apiError.details.slice(0, MAX_DETAILS).map((detail, index) => (
            <li key={index} className="rounded bg-ink-900 px-2 py-1">
              {describeDetail(detail)}
            </li>
          ))}
          {apiError.details.length > MAX_DETAILS && (
            <li className="px-2 text-slate-400">…and {apiError.details.length - MAX_DETAILS} more</li>
          )}
        </ul>
      )}
      {onRetry && !insufficient && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-1.5 rounded-md border border-ink-600 bg-ink-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-ink-700"
        >
          <RefreshCw className="size-3.5" aria-hidden /> Try again
        </button>
      )}
    </div>
  );
}

/** Renders loading, error, or the data of a query. */
export function QueryView<T>({
  query,
  children,
  loadingLabel,
  minHeight,
}: {
  query: UseQueryResult<T>;
  children: (data: T) => ReactNode;
  loadingLabel?: string;
  minHeight?: number;
}) {
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (query.data === undefined) return <LoadingState label={loadingLabel} minHeight={minHeight} />;
  return <>{children(query.data)}</>;
}
