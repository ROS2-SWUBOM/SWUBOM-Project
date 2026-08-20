import type { FindingsData, ImpactData, NisReport, SbomPackage, Summary, WorkspaceSummary } from "./types";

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

export const getSummary = () => get<Summary>("summary");
export const getPackages = () => get<SbomPackage[]>("sbom");
export const getFindings = () => get<FindingsData>("findings");
export const getImpact = () => get<ImpactData>("impact");
export const getNis = () => get<NisReport>("nis");
export const getWorkspaces = () => get<WorkspaceSummary[]>("workspaces");
