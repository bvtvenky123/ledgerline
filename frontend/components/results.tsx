"use client";
import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { api } from "@/lib/api";

const pct = (x: number | null | undefined) => (x == null ? "N/A" : `${(x * 100).toFixed(1)}%`);
const usd = (x: string | null | undefined, d = 4) => (x == null ? "unknown" : `$${Number(x).toFixed(d)}`);
const ms = (x: number | null | undefined) => (x == null ? "N/A" : `${Math.round(x).toLocaleString()} ms`);

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-md border p-3">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 text-xl font-semibold tabular-nums">{value}</div>
      {hint && <div className="mt-0.5 text-[11px] text-muted-foreground">{hint}</div>}
    </div>
  );
}

export function ResultsView({ active }: { active: boolean }) {
  const [r, setR] = useState<Record<string, any> | null>(null);
  useEffect(() => { if (active) api.results().then(setR).catch(() => setR(null)); }, [active]);
  if (!r) return <p className="text-sm text-muted-foreground">Loading…</p>;
  const m = r.evaluation;
  const ops = r.operations;
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle>Evaluation (saved real run)</CardTitle>
            {m ? <Badge variant="secondary">{m.run.split} · {m.run.model_id} · {m.run.run_id}</Badge> : <Badge variant="warn">PENDING</Badge>}
            {m && <Badge variant="warn">{m.labels_status}</Badge>}
          </div>
          <CardDescription>{m ? m.caveat : r.evaluation_status}</CardDescription>
        </CardHeader>
        {m && (
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
              <Stat label="Field F1" value={pct(m.fields.f1)} hint={`P ${pct(m.fields.precision)} · R ${pct(m.fields.recall)}`} />
              <Stat label="Field error rate" value={pct(m.fields.field_error_rate)} hint="wrong + missing + invented" />
              <Stat label="Straight-through" value={pct(m.straight_through_rate)} hint={`${m.auto_posted}/${m.n_attempted} auto-posted (sim.)`} />
              <Stat label="False auto-posts" value={String(m.false_auto_posts)} hint={`error among auto-posted ${pct(m.auto_post_field_error)}`} />
              <Stat label="Routing accuracy" value={pct(m.routing_accuracy)} />
              <Stat label="Duplicate recall" value={pct(m.duplicate.recall)} hint={`${m.duplicate.true_positive}/${m.duplicate.seeded ?? m.duplicate.expected} seeded · precision ${pct(m.duplicate.precision)}`} />
              <Stat label="Evidence coverage" value={pct(m.evidence.coverage)} hint={`PDF ${pct(m.evidence.pdf_coverage)}; images unverified by design`} />
              <Stat label="Failures / invalid schema" value={`${m.processing_failures} / ${m.invalid_schema}`} />
              <Stat label="Model latency p50 / p95" value={`${ms(m.latency.model_p50_ms)}`} hint={`p95 ${ms(m.latency.model_p95_ms)}`} />
              <Stat label="Cost per document" value={usd(m.cost.per_document_usd, 5)} hint={m.cost.status} />
              <Stat label="Est. per 1,000 docs" value={usd(m.cost.per_1000_documents_usd, 2)} hint="application cost only; judge separate" />
              <Stat label="Tokens in / out (mean)" value={`${Math.round(m.tokens.input_mean ?? 0)} / ${Math.round(m.tokens.output_mean ?? 0)}`} />
            </div>
            <Table>
              <THead><TR><TH>Slice</TH><TH className="text-right">n</TH><TH className="text-right">Field F1</TH><TH className="text-right">Field error</TH><TH className="text-right">Routing</TH><TH className="text-right">STP</TH></TR></THead>
              <TBody>
                {Object.entries(m.per_slice as Record<string, any>).map(([k, v]) => (
                  <TR key={k}><TD>{k}</TD><TD className="text-right">{v.n}</TD><TD className="text-right">{pct(v.field_f1)}</TD><TD className="text-right">{pct(v.field_error_rate)}</TD><TD className="text-right">{pct(v.routing_accuracy)}</TD><TD className="text-right">{pct(v.stp)}</TD></TR>
                ))}
              </TBody>
            </Table>
            {m.other_runs && (
              <div className="text-xs text-muted-foreground">
                Other runs: {m.other_runs.map((o: any) => `${o.label} (${o.split}, n=${o.n}): F1 ${pct(o.field_f1)}, routing ${pct(o.routing_accuracy)}, STP ${pct(o.stp)}, false auto-posts ${o.false_auto_posts}`).join(" · ")}
              </div>
            )}
          </CardContent>
        )}
      </Card>
      <Card>
        <CardHeader><CardTitle>Operations (this demo instance)</CardTitle><CardDescription>{ops.note}</CardDescription></CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            <Stat label="Documents" value={String(ops.documents)} />
            <Stat label="Simulated ERP postings" value={String(ops.posted_simulated)} />
            <Stat label="Human decisions" value={String(ops.human_decisions)} />
            <Stat label="Median handling time" value={ops.human_handling_seconds_median == null ? "N/A" : `${ops.human_handling_seconds_median.toFixed(0)} s`} hint="demo clicks, not a user study" />
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            {Object.entries(ops.routes as Record<string, number>).map(([k, v]) => <Badge key={k} variant="outline">{k}: {v}</Badge>)}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
