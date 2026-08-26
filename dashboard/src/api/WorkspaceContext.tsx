import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useApi, type ApiResult } from "./useApi";
import { getWorkspaces } from "./client";
import type { WorkspaceSummary } from "./types";

/* 현재 선택된 워크스페이스 — 모든 상세 페이지의 데이터 소스를 결정한다.
   /data/workspaces.json 의 첫 항목(패키지 수 최대 = nav2)이 기본값이고, 선택은 localStorage 에 유지된다. */
const KEY = "swubom.ws";

interface WorkspaceValue {
  ws: string;
  setWs: (id: string) => void;
  fleet: WorkspaceSummary[];
  current: WorkspaceSummary | null;
  ready: boolean;
}

const Ctx = createContext<WorkspaceValue | null>(null);

function readStored(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const fleetApi = useApi(getWorkspaces);
  const fleet = useMemo(() => (fleetApi.data ?? []).filter((w) => w.hasDetail !== false), [fleetApi.data]);
  const [ws, setWsState] = useState<string>(() => readStored() ?? "");

  // 플릿이 로드되면 저장된 선택이 유효한지 검증, 아니면 첫 항목으로
  useEffect(() => {
    if (!fleet.length) return;
    if (!fleet.some((w) => w.id === ws)) setWsState(fleet[0].id);
  }, [fleet, ws]);

  const setWs = useCallback((id: string) => {
    setWsState(id);
    try { localStorage.setItem(KEY, id); } catch { /* ignore */ }
  }, []);

  const current = fleet.find((w) => w.id === ws) ?? null;
  const ready = fleet.length > 0 && fleet.some((w) => w.id === ws);
  const value = useMemo(() => ({ ws, setWs, fleet, current, ready }), [ws, setWs, fleet, current, ready]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useWorkspace(): WorkspaceValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useWorkspace must be used within WorkspaceProvider");
  return v;
}

/* 워크스페이스에 종속된 데이터 훅 — 선택이 바뀌면 자동으로 다시 가져온다. */
export function useWsApi<T>(getter: (ws?: string) => Promise<T>): ApiResult<T> {
  const { ws, ready } = useWorkspace();
  const fetcher = useCallback(() => {
    if (!ready) return new Promise<T>(() => { /* 플릿 로드 전 — 대기 */ });
    return getter(ws);
  }, [getter, ws, ready]);
  return useApi(fetcher);
}
