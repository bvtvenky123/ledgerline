"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { Check, ShieldAlert, X } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { api, ROUTE_LABEL, routeVariant, type Detail, type Evidence, type InboxItem } from "@/lib/api";

const FIELDS = ["vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "po_reference", "subtotal", "tax", "total", "bank_iban", "bank_swift", "bank_account_name"];
const REQUIRED = new Set(["vendor_name", "invoice_number", "invoice_date", "currency", "total"]);
const SEV: Record<string, "hold" | "warn" | "secondary"> = { hold: "hold", block: "hold", review: "warn", info: "secondary" };

function evBadge(e?: Evidence) {
  if (!e) return <Badge variant="secondary">no value</Badge>;
  if (e.status === "verified") return <Badge variant="ok" title={e.method}>{e.method === "human_review" ? "human" : "verified"}</Badge>;
  if (e.status === "unverified") return <Badge variant="warn" title="Model region estimate on an image; not verified">unverified</Badge>;
  return <Badge variant="hold">{e.status.replace("_", " ")}</Badge>;
}

export function ReviewView({ id, items, onSelect, onChanged, onMissing }: { id: string | null; items: InboxItem[]; onSelect: (id: string) => void; onChanged: () => void; onMissing: (id: string) => Promise<boolean> }) {
  const [d, setD] = useState<Detail | null>(null);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const [showRaw, setShowRaw] = useState(false);
  const openedAt = useRef<number>(Date.now());

  useEffect(() => {
    if (!id) return;
    setD(null); setEdits({}); setNote(""); setMsg(null); openedAt.current = Date.now();
    let cancelled = false;
    api.detail(id).then((nd) => { if (!cancelled) setD(nd); }).catch(async (e) => {
      if (cancelled) return;
      if ((e as { status?: number }).status === 404) {
        setMsg("This document was replaced when the demo was reseeded. Reloading the Inbox…");
        const ok = await onMissing(id);
        if (!ok && !cancelled) setMsg("This document is no longer in the demo (it was reset). Choose one from the Inbox.");
        return;
      }
      setMsg(String(e.message));
    });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const cur = d?.current ?? d?.original ?? null;
  const evByField = useMemo(() => Object.fromEntries((cur?.evidence ?? []).map((e) => [e.field, e])), [cur]);

  if (!id) {
    return (
      <Card><CardContent className="p-6 text-sm text-muted-foreground">
        Select a document from the Inbox.
        <div className="mt-3 flex flex-wrap gap-2">{items.slice(0, 8).map((i) => <Button key={i.id} size="sm" variant="outline" onClick={() => onSelect(i.id)}>{i.case_id ?? i.filename}</Button>)}</div>
      </CardContent></Card>
    );
  }
  if (!d) return <p className="text-sm text-muted-foreground">{msg ?? "Loading…"}</p>;

  const inv = (cur?.invoice ?? {}) as Record<string, any>;
  const locked = !!d.posting;
  const route = cur?.route ?? null;

  const saveCorrections = async () => {
    const changes = Object.fromEntries(Object.entries(edits).map(([k, v]) => [k, v === "" ? null : v]));
    if (!Object.keys(changes).length) return;
    try { const nd = await api.correct(d.document.id, changes); setD(nd); setEdits({}); setMsg("Corrections saved and revalidated by code."); onChanged(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const decide = async (action: string) => {
    const secs = (Date.now() - openedAt.current) / 1000;
    try { const nd = await api.decide(d.document.id, action, note, secs); setD(nd); setMsg(nd.message ?? (action === "reject" ? "Rejected." : "Posted to SIMULATED ERP.")); onChanged(); }
    catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle className="truncate">{d.document.case_id ?? d.document.filename}</CardTitle>
          <CardDescription>
            Boxes: <span className="text-ok">solid = located in PDF text</span> · <span className="text-warn">dashed = model estimate (unverified)</span>
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="relative w-full overflow-hidden rounded-md border bg-white">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={api.previewUrl(d.document.id)} alt="Document preview" className="block h-auto w-full" />
            {(cur?.evidence ?? []).filter((e) => e.bbox && e.bbox.length === 4).map((e) => {
              const [x0, y0, x1, y1] = e.bbox as number[];
              const verified = e.status === "verified";
              return (
                <div key={e.field} title={`${e.field}: ${e.quote ?? ""}`}
                  className={`absolute rounded-sm border-2 ${verified ? "border-ok bg-ok/10" : "border-dashed border-warn bg-warn/10"} ${hover === e.field ? "ring-2 ring-primary" : ""}`}
                  style={{ left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${Math.max(x1 - x0, 0.005) * 100}%`, height: `${Math.max(y1 - y0, 0.005) * 100}%` }} />
              );
            })}
          </div>
        </CardContent>
      </Card>

      <div className="space-y-4 min-w-0">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center gap-2">
              {route ? <Badge variant={routeVariant(route)} className="text-sm">{ROUTE_LABEL[route] ?? route}</Badge> : <Badge variant="secondary">Not processed</Badge>}
              {d.posting && <Badge variant="ok">SIMULATED ERP entry #{d.posting.id}</Badge>}
              {cur?.revalidated_after_corrections && <Badge variant="outline">Revalidated after corrections</Badge>}
            </div>
            <CardDescription className="mt-1">
              {cur?.meta?.source === "replay" ? `Replay of saved model output (${cur.meta.model_id}, prompt ${cur.meta.prompt_hash}, run ${cur.meta.run_ref ?? "?"}); checks recomputed by current code.` :
                cur?.meta?.source === "live" ? `Live call: ${cur.meta.model_id}, prompt ${cur.meta.prompt_hash}.` : d.original?.message ?? ""}
              {cur?.meta?.latency_ms != null && ` Model latency ${Math.round(cur.meta.latency_ms)} ms.`}
              {cur?.trace_id && ` Trace ${cur.trace_id.slice(0, 12)}.`}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {(cur?.findings ?? []).length === 0 && cur?.route === "auto_post" && <p className="text-sm text-ok">All deterministic checks passed; required evidence verified.</p>}
            {(cur?.findings ?? []).map((f, i) => (
              <div key={i} className="flex items-start gap-2 text-sm">
                <Badge variant={SEV[f.severity] ?? "secondary"} className="mt-0.5 shrink-0">{f.code}</Badge>
                <span className="min-w-0 break-words">{f.message}{f.overridable && <span className="text-xs text-muted-foreground"> (reviewer may override with a note)</span>}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        {cur?.invoice && (
          <Card>
            <CardHeader><CardTitle>Extracted fields</CardTitle><CardDescription>Missing values stay empty. Edit to correct; code revalidates before any posting.</CardDescription></CardHeader>
            <CardContent>
              <Table>
                <THead><TR><TH>Field</TH><TH>Value</TH><TH>Evidence</TH><TH className="hidden xl:table-cell">Quote</TH></TR></THead>
                <TBody>
                  {FIELDS.map((f) => (
                    <TR key={f} onMouseEnter={() => setHover(f)} onMouseLeave={() => setHover(null)}>
                      <TD className="whitespace-nowrap text-xs">{f}{REQUIRED.has(f) && <span className="text-hold">*</span>}</TD>
                      <TD className="min-w-[140px]">
                        <Input disabled={locked} value={edits[f] ?? (inv[f] ?? "")} placeholder="null"
                          onChange={(e) => setEdits({ ...edits, [f]: e.target.value })} className={edits[f] !== undefined ? "border-primary" : ""} />
                      </TD>
                      <TD>{inv[f] != null ? evBadge(evByField[f]) : <span className="text-xs text-muted-foreground">—</span>}</TD>
                      <TD className="hidden max-w-[220px] truncate text-xs text-muted-foreground xl:table-cell" title={evByField[f]?.quote ?? ""}>{evByField[f]?.quote ?? ""}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
              {(inv.line_items ?? []).length > 0 && (
                <details className="mt-3 text-sm">
                  <summary className="cursor-pointer text-xs text-muted-foreground">{inv.line_items.length} line items</summary>
                  <Table>
                    <THead><TR><TH>Description</TH><TH className="text-right">Qty</TH><TH className="text-right">Unit</TH><TH className="text-right">Amount</TH></TR></THead>
                    <TBody>{inv.line_items.map((li: any, i: number) => (
                      <TR key={i}><TD className="text-xs">{li.description}</TD><TD className="text-right tabular-nums">{li.quantity}</TD><TD className="text-right tabular-nums">{li.unit_price}</TD><TD className="text-right tabular-nums">{li.amount}</TD></TR>
                    ))}</TBody>
                  </Table>
                </details>
              )}
              <div className="mt-3 flex justify-end">
                <Button size="sm" variant="secondary" disabled={locked || Object.keys(edits).length === 0} onClick={saveCorrections}>Save corrections & revalidate</Button>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Review decision</CardTitle>
            <CardDescription>Handling time is timed from opening this document to the decision, separately from model latency.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {route === "hold_bank" && <p className="flex items-center gap-2 text-sm text-hold"><ShieldAlert className="size-4" />Bank-detail change: hold cannot be released in this demo. Verify out of band with the vendor.</p>}
            <Textarea placeholder="Reviewer note (required to approve a document that needed review)" value={note} onChange={(e) => setNote(e.target.value)} disabled={locked} />
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => decide("approve_post")} disabled={locked || !cur?.invoice || route === "hold_bank" || route === "duplicate"}><Check />Approve & post (SIMULATED)</Button>
              <Button variant="outline" onClick={() => decide("reject")} disabled={locked}><X />Reject</Button>
            </div>
            {msg && <p className="rounded-md bg-muted p-2 text-sm">{msg}</p>}
            {(d.actions.length > 0 || d.corrections.length > 0) && (
              <div className="pt-2 text-xs text-muted-foreground">
                <div className="font-medium text-foreground">Audit trail</div>
                {d.corrections.map((c, i) => <div key={`c${i}`}>correction · {c.field}: {c.old_value ?? "null"} → {c.new_value ?? "null"}</div>)}
                {d.actions.map((a, i) => <div key={`a${i}`}>{a.action} → {a.outcome}{a.handling_seconds != null && ` · ${a.handling_seconds.toFixed(0)} s`}{a.note && ` · “${a.note}”`}</div>)}
              </div>
            )}
            <button className="text-xs text-muted-foreground underline" onClick={() => setShowRaw(!showRaw)}>{showRaw ? "Hide" : "Show"} original model output</button>
            {showRaw && <pre className="max-h-72 overflow-auto rounded-md bg-muted p-2 text-[11px]">{JSON.stringify(d.original?.raw_extraction ?? d.original, null, 2)}</pre>}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
