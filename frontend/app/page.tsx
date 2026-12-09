"use client";
import { useCallback, useEffect, useState } from "react";
import { BarChart3, FileSearch, Inbox as InboxIcon, Moon, Sun } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { InboxView } from "@/components/inbox";
import { ReviewView } from "@/components/review";
import { ResultsView } from "@/components/results";
import { api, type InboxItem } from "@/lib/api";

export default function Home() {
  const [tab, setTab] = useState("inbox");
  const [items, setItems] = useState<InboxItem[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [cfg, setCfg] = useState<Record<string, any> | null>(null);
  const [dark, setDark] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try { setItems(await api.inbox()); setErr(null); } catch (e) { setErr(String((e as Error).message)); }
  }, []);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
    refresh();
    api.config().then(setCfg).catch(() => setCfg(null));
  }, [refresh]);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try { localStorage.setItem("ll-theme", next ? "dark" : "light"); } catch { /* storage unavailable */ }
  };

  const open = (id: string) => { setSelected(id); setTab("review"); };

  // Document IDs are regenerated whenever the demo state is reseeded (Reset demo, or a restart of the free
  // instance, which re-seeds its ephemeral SQLite). A tab opened earlier can therefore hold an ID that no longer
  // exists. When a detail request returns 404, reload the Inbox and reopen the same seeded case under its new ID.
  const recover = useCallback(async (staleId: string): Promise<boolean> => {
    const prev = items.find((i) => i.id === staleId);
    for (let attempt = 0; attempt < 5; attempt++) {
      let fresh: InboxItem[];
      try { fresh = await api.inbox(); } catch { fresh = []; }
      if (fresh.length) setItems(fresh);
      if (!prev?.case_id || prev.source !== "seeded") break;
      const match = fresh.find((i) => i.case_id === prev.case_id && i.source === "seeded" && i.id !== staleId);
      if (match) { setSelected(match.id); return true; }
      await new Promise((r) => setTimeout(r, 3000)); // a reset may still be reseeding
    }
    setSelected(null);
    return false;
  }, [items]);

  const afterReset = useCallback(async () => { setSelected(null); await refresh(); }, [refresh]);
  const replay = cfg?.replay;

  return (
    <main className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b pb-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold tracking-tight">Ledgerline</h1>
            <Badge variant="outline">Synthetic data</Badge>
            <Badge variant="warn">ERP posting SIMULATED</Badge>
          </div>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Invoice review for a fictional AP team (Cargoway). One extraction call per document, deterministic controls, human review.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={replay ? "secondary" : "outline"} title={replay?.description ?? "Mode"}>
            {cfg?.live_calls_enabled ? "Live-capable (token required)" : replay ? `Recorded run: ${replay.n_records} synthetic cases · ${replay.model_id} · ${replay.label}` : "Replay: PENDING (no saved run yet)"}
          </Badge>
          <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label="Toggle dark mode">
            {dark ? <Sun /> : <Moon />}
          </Button>
        </div>
      </header>
      {replay && !cfg?.live_calls_enabled && (
        <p className="mt-3 rounded-md border bg-muted/50 p-2 text-xs text-muted-foreground">
          {replay.description} Documents without a recorded output show as Not processed; no model call is made here.
        </p>
      )}
      {err && <p className="mt-3 rounded-md border border-hold/40 bg-hold/10 p-2 text-sm text-hold">API error: {err}</p>}
      <Tabs value={tab} onValueChange={setTab} className="mt-4">
        <TabsList>
          <TabsTrigger value="inbox"><InboxIcon />Inbox</TabsTrigger>
          <TabsTrigger value="review"><FileSearch />Review</TabsTrigger>
          <TabsTrigger value="results"><BarChart3 />Results</TabsTrigger>
        </TabsList>
        <TabsContent value="inbox"><InboxView items={items} cfg={cfg} onOpen={open} onChanged={refresh} onReset={afterReset} /></TabsContent>
        <TabsContent value="review"><ReviewView id={selected} items={items} onSelect={setSelected} onChanged={refresh} onMissing={recover} /></TabsContent>
        <TabsContent value="results"><ResultsView active={tab === "results"} /></TabsContent>
      </Tabs>
      <footer className="mt-8 border-t pt-3 text-xs text-muted-foreground">
        Simulated engagement. No real customer, payments or ERP. Demo state is local SQLite and resets on redeploy.
      </footer>
    </main>
  );
}
