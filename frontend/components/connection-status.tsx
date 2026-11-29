"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, CheckCircle2, LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiClientError, checkHealth } from "@/lib/api";

type State = { status: "idle" | "loading" | "success" | "error"; message: string };

export function ConnectionStatus() {
  const [state, setState] = useState<State>({ status: "idle", message: "Check that the service is reachable." });
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  async function check() {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setState({ status: "loading", message: "Checking connection…" });
    try {
      await checkHealth(current.signal);
      if (!current.signal.aborted) setState({ status: "success", message: "Service connected." });
    } catch (error) {
      if (!current.signal.aborted) setState({ status: "error", message: error instanceof ApiClientError ?
        error.message : "The service is unavailable. Please try again." });
    }
  }

  return <div className="flex flex-col gap-4 border-t border-border pt-6 sm:flex-row sm:items-center sm:justify-between">
    <p role="status" aria-live="polite" className="flex items-center gap-2 text-sm text-muted-foreground">
      {state.status === "success" && <CheckCircle2 aria-hidden="true" className="h-4 w-4 text-emerald-700" />}
      {state.message}
    </p>
    <Button variant="outline" onClick={check} disabled={state.status === "loading"}>
      {state.status === "loading" ? <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" /> :
        <ArrowRight aria-hidden="true" className="h-4 w-4" />}
      {state.status === "loading" ? "Checking…" : "Check connection"}
    </Button>
  </div>;
}
