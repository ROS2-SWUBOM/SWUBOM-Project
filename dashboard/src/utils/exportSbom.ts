import { getPackages, sbomCdxUrl } from "../api/client";
import type { SbomPackage } from "../api/types";

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/* 파이프라인이 생성한 CycloneDX 문서를 우선 제공하고,
   없으면 로드된 패키지 목록으로 최소 CycloneDX 1.5를 조립한다. */
export async function downloadSbom(ws?: string, pkgs?: SbomPackage[]): Promise<void> {
  const fname = ws ? `${ws}_sbom.cdx.json` : "ros2_sbom.cdx.json";
  try {
    const res = await fetch(sbomCdxUrl(ws));
    /* 파일이 없을 때 정적 서버(vite preview 등)는 SPA 폴백으로 index.html 을 200 으로 돌려준다.
       status 만 보면 HTML 이 .cdx.json 으로 저장되므로, 실제 CycloneDX JSON 인지 확인한다. */
    if (res.ok) {
      const text = await res.text();
      let doc: unknown = null;
      try { doc = JSON.parse(text); } catch { /* HTML 등 — 아래 조립으로 */ }
      if (doc && typeof doc === "object" && (doc as { bomFormat?: string }).bomFormat === "CycloneDX") {
        triggerDownload(new Blob([text], { type: "application/vnd.cyclonedx+json" }), fname);
        return;
      }
    }
  } catch {
    /* fall through to client-side assembly */
  }

  pkgs = pkgs ?? (await getPackages(ws));

  const bom = {
    bomFormat: "CycloneDX",
    specVersion: "1.5",
    version: 1,
    metadata: {
      timestamp: new Date().toISOString(),
      tools: [{ vendor: "SWUBOM", name: "swubom-dashboard", version: "0.1.0" }],
    },
    components: pkgs.map((p) => ({
      type: "library",
      name: p.name,
      version: p.version,
      purl: p.purl,
      "bom-ref": p.purl,
      ...(p.license !== "—" && {
        licenses: [{ license: { name: p.license } }],
      }),
    })),
  };
  triggerDownload(
    new Blob([JSON.stringify(bom, null, 2)], { type: "application/json" }),
    fname,
  );
}
