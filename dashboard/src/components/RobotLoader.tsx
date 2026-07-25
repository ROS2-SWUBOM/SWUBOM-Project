import { useI18n } from "../i18n/I18nContext";

/* Line-art loading indicator — instrument-style mech emblem in a single accent hue.
   Motion: counter-rotating reticle arcs, visor scan sweep, pulsing chest core.
   Rotation is kept (slower) even under prefers-reduced-motion so the loader
   always reads as "working" — see the media override in app.css. */
export function RobotLoader() {
  const { t } = useI18n();
  return (
    <div className="robot-loader" role="status" aria-live="polite" aria-label={t("loadingScan")}>
      <svg className="rl-svg" viewBox="0 0 160 160" fill="none" aria-hidden="true">
        {/* counter-rotating reticle arcs */}
        <g className="rl-orbit">
          <path d="M80 14 A66 66 0 0 1 146 80" className="rl-arc" />
          <path d="M80 146 A66 66 0 0 1 14 80" className="rl-arc" />
        </g>
        <g className="rl-orbit2">
          <path d="M136 80 A56 56 0 0 1 80 136" className="rl-arc rl-arc2" />
          <path d="M24 80 A56 56 0 0 1 80 24" className="rl-arc rl-arc2" />
        </g>
        {/* crosshair ticks */}
        <g className="rl-ticks">
          <line x1="80" y1="4" x2="80" y2="10" className="rl-line" />
          <line x1="80" y1="150" x2="80" y2="156" className="rl-line" />
          <line x1="4" y1="80" x2="10" y2="80" className="rl-line" />
          <line x1="150" y1="80" x2="156" y2="80" className="rl-line" />
        </g>
        {/* mech head — chamfered plate, visor with scanning bar */}
        <g className="rl-bot">
          {/* antenna stubs */}
          <line x1="68" y1="46" x2="68" y2="40" className="rl-line rl-draw" />
          <line x1="92" y1="46" x2="92" y2="40" className="rl-line rl-draw" />
          {/* head plate */}
          <path d="M62 46 h36 l8 8 v20 l-8 8 h-36 l-8 -8 v-20 z" className="rl-line rl-draw" />
          {/* visor */}
          <rect x="63" y="58" width="34" height="11" rx="2" className="rl-line rl-draw" />
          <line x1="67" y1="63.5" x2="74" y2="63.5" className="rl-scanbar" />
          {/* side sensor pods */}
          <line x1="48" y1="56" x2="48" y2="72" className="rl-line rl-draw" />
          <line x1="112" y1="56" x2="112" y2="72" className="rl-line rl-draw" />
          {/* neck */}
          <line x1="80" y1="82" x2="80" y2="90" className="rl-line rl-draw" />
          {/* shoulder frame (cropped torso) */}
          <path d="M54 112 v-8 l10 -8 h32 l10 8 v8" className="rl-line rl-draw" />
          {/* chest core */}
          <path d="M80 98 l5.5 5.5 l-5.5 5.5 l-5.5 -5.5 z" className="rl-core" />
        </g>
      </svg>
      <div className="rl-text mono">
        {t("loadingScan")}
        <span className="rl-dots"><i>.</i><i>.</i><i>.</i></span>
      </div>
    </div>
  );
}
