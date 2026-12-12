import { ExternalLink, FileText, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { DataTable } from "../components/charts/DataTable";
import { Badge } from "../components/ui/Badge";
import { Card, CardBody, CardHeader } from "../components/ui/Card";
import { NoteList } from "../components/ui/Notice";
import { PageHeader } from "../components/ui/PageHeader";
import { QueryView } from "../components/ui/States";
import { useSources } from "../hooks/queries";
import type { DataSource, Sources } from "../types/api";
import { formatDateTime, formatNumber, formatRatio } from "../utils/format";

const DATA_TYPE: Record<DataSource["data_type"], { label: string; tone: "teal" | "amber" | "red" }> = {
  real: { label: "Real data", tone: "teal" },
  estimated: { label: "Estimated", tone: "amber" },
  synthetic: { label: "Synthetic", tone: "red" },
};

function ExtLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer noopener"
      className="inline-flex items-center gap-1 break-all text-teal-300 underline-offset-2 hover:text-teal-200 hover:underline"
    >
      {children}
      <ExternalLink className="size-3 shrink-0" aria-hidden />
    </a>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-1 py-2 sm:grid-cols-[180px_minmax(0,1fr)] sm:gap-4">
      <dt className="text-xs font-medium text-slate-400">{label}</dt>
      <dd className="text-sm text-slate-200">{children}</dd>
    </div>
  );
}

function SourceCard({ source }: { source: DataSource }) {
  const type = DATA_TYPE[source.data_type];
  return (
    <Card>
      <CardHeader
        title={source.name}
        subtitle={source.provider}
        actions={
          <Badge tone={type.tone} icon={ShieldCheck}>
            {type.label}
          </Badge>
        }
      />
      <CardBody className="space-y-5">
        <dl className="divide-y divide-ink-700/60">
          <Field label="Distributed by">
            {source.distributed_by}
            <div className="mt-1">
              <ExtLink href={source.dataset_url}>{source.dataset_url}</ExtLink>
            </div>
          </Field>
          <Field label="Original source">
            <ExtLink href={source.original_source_url}>{source.original_source_url}</ExtLink>
          </Field>
          <Field label="Licence">{source.license}</Field>
          <Field label="Attribution">{source.attribution}</Field>
          {source.citation && <Field label="Related publication (please cite)">{source.citation}</Field>}
          <Field label="Unit">{source.unit}</Field>
          <Field label="Resolution">{source.resolution}</Field>
          <Field label="Time zone">{source.time_zone}</Field>
          <Field label="Used for">
            <div className="flex flex-wrap gap-1.5">
              {source.used_for.map((u) => (
                <Badge key={u} tone="neutral">
                  {u}
                </Badge>
              ))}
            </div>
          </Field>
          <Field label="Files in this project">
            <ul className="space-y-0.5">
              {source.files.map((f) => (
                <li key={f} className="inline-flex items-center gap-1.5 font-mono text-xs text-slate-300">
                  <FileText className="size-3.5 text-slate-500" aria-hidden />
                  {f}
                </li>
              ))}
            </ul>
          </Field>
        </dl>
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Coverage after cleaning</h3>
          <DataTable
            caption={`Coverage of ${source.name}`}
            rows={source.coverage}
            rowKey={(r) => r.series}
            columns={[
              { key: "s", header: "Series", render: (r) => r.label },
              { key: "f", header: "First hour (local)", render: (r) => formatDateTime(r.first_hour) },
              { key: "l", header: "Last hour (local)", render: (r) => formatDateTime(r.last_hour) },
              { key: "h", header: "Hours with a value", align: "right", render: (r) => formatNumber(r.hours_with_value, 0) },
              {
                key: "m",
                header: "Missing",
                align: "right",
                render: (r) => {
                  const total = r.hours_with_value + r.missing_hours;
                  return `${formatNumber(r.missing_hours, 0)} (${formatRatio(total ? r.missing_hours / total : 0, 1)})`;
                },
              },
              { key: "n", header: "Note", render: (r) => <span className="text-slate-400">{r.note ?? ""}</span> },
            ]}
          />
        </div>
        <NoteList title="Notes" items={source.notes} />
      </CardBody>
    </Card>
  );
}

function SourcesContent({ data }: { data: Sources }) {
  const { provenance } = data;
  return (
    <div className="space-y-6">
      {data.sources.map((source) => (
        <SourceCard key={source.id} source={source} />
      ))}

      <Card>
        <CardHeader
          title="Data cleaning applied at load time"
          subtitle="Values that cannot be real are set to missing and reported here. The one fill rule: a blank solar hour with the sun below the horizon is set to 0; missing daylight hours stay unknown."
        />
        <CardBody>
          <DataTable
            caption="Cleaning rules"
            rows={data.cleaning}
            rowKey={(r, i) => `${r.dataset}-${r.series}-${i}`}
            maxHeight={420}
            emptyText="No values needed cleaning."
            columns={[
              { key: "d", header: "Dataset", render: (r) => r.dataset },
              { key: "s", header: "Series", render: (r) => r.series },
              { key: "r", header: "Rule", render: (r) => <span className="text-slate-300">{r.rule}</span> },
              { key: "a", header: "Hours affected", align: "right", render: (r) => formatNumber(r.affected_hours, 0) },
            ]}
          />
        </CardBody>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Conventions" />
          <CardBody>
            <NoteList items={data.conventions} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Measured, calculated and estimated values" />
          <CardBody className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Badge tone="teal">Measured: a value from the dataset</Badge>
              <Badge tone="neutral">Calculated: computed from it</Badge>
              <Badge tone="amber">Estimated: a model or an assumption</Badge>
            </div>
            <NoteList items={data.derived_values} />
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Considered but not used" subtitle="Available datasets that were left out, and why" />
        <CardBody>
          <ul className="space-y-3">
            {data.not_used.map((u) => (
              <li key={u.name} className="rounded-lg border border-ink-700 bg-ink-900/60 px-4 py-3">
                <p className="text-sm font-medium text-slate-100">{u.name}</p>
                <p className="mt-1 text-sm text-slate-400">{u.reason}</p>
                <p className="mt-1 text-xs">
                  <ExtLink href={u.url}>{u.url}</ExtLink>
                </p>
              </li>
            ))}
          </ul>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Provenance" subtitle="Exactly which version of the data this app uses" />
        <CardBody>
          <dl className="divide-y divide-ink-700/60">
            <Field label="Repository">
              {provenance.repository ? <ExtLink href={provenance.repository}>{provenance.repository}</ExtLink> : "—"}
            </Field>
            <Field label="Commit">
              <span className="font-mono text-xs">{provenance.commit ?? "—"}</span>
            </Field>
            <Field label="Bundle prepared">{provenance.prepared_at ? provenance.prepared_at.replace("T", " ").replace("Z", " UTC") : "—"}</Field>
            <Field label="How to rebuild">
              <code className="rounded bg-ink-900 px-1.5 py-0.5 font-mono text-xs text-slate-300">
                python backend/scripts/prepare_finki_data.py --download
              </code>
            </Field>
          </dl>
        </CardBody>
      </Card>
    </div>
  );
}

export default function SourcesPage() {
  const sources = useSources();
  return (
    <>
      <PageHeader
        title="Data Sources"
        description="Where every number in WattWise comes from, under which licence, how the data was cleaned, and what was deliberately left out."
      />
      <QueryView query={sources} loadingLabel="Loading data sources…">
        {(data) => <SourcesContent data={data} />}
      </QueryView>
    </>
  );
}
