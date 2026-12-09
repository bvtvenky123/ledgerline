"use client";
import { useRef, useState } from "react";
import { RotateCcw, Upload } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { api, ROUTE_LABEL, routeVariant, type InboxItem } from "@/lib/api";

export function InboxView({ items, cfg, onOpen, onChanged, onReset }: { items: InboxItem[]; cfg: Record<string, any> | null; onOpen: (id: string) => void; onChanged: () => void; onReset: () => Promise<void> }) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetMsg, setResetMsg] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const lim = cfg?.limits;

  const doUpload = async () => {
    const f = fileRef.current?.files?.[0];
    if (!f) return;
    setBusy(true); setMsg(null);
    try {
      const d = await api.upload(f, token || undefined);
      setMsg(d.original?.status === "processed" ? "Processed." : d.original?.message ?? "Stored.");
      onChanged();
      onOpen(d.document.id);
    } catch (e) { setMsg(`Rejected: ${(e as Error).message}`); }
    finally { setBusy(false); if (fileRef.current) fileRef.current.value = ""; }
  };

  const doReset = async () => {
    if (!window.confirm("Reset demo? This deletes all corrections, decisions and simulated postings, then reseeds the examples.")) return;
    // Reseeding takes several seconds on the free instance and gives every document a new ID. Lock the list
    // until it finishes, so nobody opens an ID that is being deleted, and always reload the list afterwards.
    setResetting(true); setResetMsg(null);
    try {
      await api.reset();
      setResetMsg("Demo reset: examples reseeded.");
    } catch (e) {
      setResetMsg(`Reset failed (${(e as Error).message}). The list has been reloaded.`);
    } finally {
      await onReset();
      setResetting(false);
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <div>
            <CardTitle>Inbox</CardTitle>
            <CardDescription>Seeded synthetic examples and uploads. Select one to review.</CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={doReset} disabled={resetting}><RotateCcw />{resetting ? "Resetting… (about 15 s)" : "Reset demo"}</Button>
        </CardHeader>
        <CardContent>
          {resetting && <p className="mb-2 rounded-md bg-muted p-2 text-xs">Reseeding the examples. The list will reload when it finishes.</p>}
          {!resetting && resetMsg && <p className="mb-2 rounded-md bg-muted p-2 text-xs">{resetMsg}</p>}
          <Table className={resetting ? "pointer-events-none opacity-50" : undefined} aria-busy={resetting}>
            <THead><TR><TH>Document</TH><TH className="hidden sm:table-cell">Vendor</TH><TH className="text-right">Total</TH><TH>Outcome</TH><TH className="hidden md:table-cell">Source</TH></TR></THead>
            <TBody>
              {items.map((i) => (
                <TR key={i.id} className="cursor-pointer hover:bg-muted/60" onClick={() => { if (!resetting) onOpen(i.id); }}>
                  <TD className="font-medium">
                    <div className="max-w-[180px] truncate">{i.case_id ?? i.filename}</div>
                    <div className="text-xs text-muted-foreground">{i.media_type === "application/pdf" ? "PDF" : "Image"}</div>
                  </TD>
                  <TD className="hidden max-w-[200px] truncate sm:table-cell">{i.vendor ?? "—"}</TD>
                  <TD className="text-right tabular-nums">{i.total ? `${i.total} ${i.currency ?? ""}` : "—"}</TD>
                  <TD>
                    {i.route ? <Badge variant={routeVariant(i.route)}>{ROUTE_LABEL[i.route] ?? i.route}</Badge>
                      : <Badge variant="secondary" title={i.message ?? ""}>Not processed</Badge>}
                    {i.posted && i.route !== "auto_post" && <Badge variant="ok" className="ml-1">Posted (sim.)</Badge>}
                    {i.last_action === "rejected" && <Badge variant="secondary" className="ml-1">Rejected</Badge>}
                  </TD>
                  <TD className="hidden text-xs text-muted-foreground md:table-cell">{i.source} · {i.mode ?? "—"}</TD>
                </TR>
              ))}
              {items.length === 0 && <TR><TD colSpan={5} className="py-6 text-center text-muted-foreground">No documents.</TD></TR>}
            </TBody>
          </Table>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Upload</CardTitle>
          <CardDescription>
            Single-page PDF, PNG or JPEG · max {lim?.max_upload_mb ?? 5} MB · images {lim?.image_px?.[0] ?? 300}–{lim?.image_px?.[1] ?? 4000} px. Validated on the server.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          <input ref={fileRef} type="file" accept="application/pdf,image/png,image/jpeg" className="block w-full text-sm file:mr-2 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-1.5 file:text-sm" />
          <Input type="password" placeholder="Live token (optional, server-authorised)" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" />
          <Button onClick={doUpload} disabled={busy} className="w-full"><Upload />{busy ? "Processing…" : "Upload & process"}</Button>
          <p className="text-xs text-muted-foreground">
            {cfg?.live_calls_enabled ? "Live extraction needs a valid server-side token and is rate-limited and budget-capped." : "Public demo runs in replay mode: uploads are validated and stored, but no paid model call is made."}
          </p>
          {msg && <p className="rounded-md bg-muted p-2 text-xs">{msg}</p>}
        </CardContent>
      </Card>
    </div>
  );
}
