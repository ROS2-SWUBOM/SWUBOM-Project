import type { FindingsData, ImpactData, NisReport, ReportManifest, SbomPackage, Summary, WorkspaceSummary } from "./types";

/* All dashboard data flows through this module.
   During development it reads static JSON from public/data/.
   When the FastAPI backend exists, point VITE_API_BASE at it —
   no page code changes needed. */
const API_BASE = import.meta.env.VITE_API_BASE ?? "/data";
const suffix = API_BASE === "/data" ? ".json" : "";

const cache = new Map<string, Promise<unknown>>();

function get<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    const p = fetch(`${API_BASE}/${path}${suffix}`).then((res) => {
      if (!res.ok) {
        cache.delete(path);
        throw new Error(`API ${path} failed: ${res.status}`);
      }
      return res.json();
    });
    cache.set(path, p);
  }
  return cache.get(path) as Promise<T>;
}

/* 워크스페이스별 데이터: /data/ws/<id>/<file>.json (export_dashboard.py --all-workspaces).
   ws 를 생략하면 루트의 레거시 단일 파일(/data/<file>.json)을 읽는다. */
const wsPath = (ws: string | undefined, file: string) => (ws ? `ws/${encodeURIComponent(ws)}/${file}` : file);

export const getSummary = (ws?: string) => get<Summary>(wsPath(ws, "summary"));
export const getPackages = (ws?: string) => get<SbomPackage[]>(wsPath(ws, "sbom"));
export const getFindings = (ws?: string) => get<FindingsData>(wsPath(ws, "findings"));
export const getImpact = (ws?: string) => get<ImpactData>(wsPath(ws, "impact"));
export const getNis = (ws?: string) => get<NisReport>(wsPath(ws, "nis"));
export const getReports = (ws?: string) => get<ReportManifest>(wsPath(ws, "reports"));
export const getWorkspaces = () => get<WorkspaceSummary[]>("workspaces");

/* 정적 파일 URL (API_BASE와 무관) */
export const reportPdfUrl = (ws: string, file: string) => `/reports/${encodeURIComponent(ws)}/${encodeURIComponent(file)}`;
export const sbomCdxUrl = (ws?: string) => `/data/${wsPath(ws, "sbom.cdx")}.json`;
