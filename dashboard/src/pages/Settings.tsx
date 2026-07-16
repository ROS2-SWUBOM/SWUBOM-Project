import { useState } from "react";
import { useI18n } from "../i18n/I18nContext";
import { useTheme } from "../theme/ThemeContext";
import { PageHead } from "../components/PageHead";

const INTERFACES = ["/cmd_vel", "/initialpose", "/navigate_to_pose", "/follow_path", "/emergency_stop"];

function Toggle({ pressed, onClick, label }: { pressed: boolean; onClick?: () => void; label: string }) {
  return <button className="toggle" aria-pressed={pressed} aria-label={label} onClick={onClick} />;
}

export function Settings() {
  const { t } = useI18n();
  const { theme, toggle } = useTheme();
  const [autoRescan, setAutoRescan] = useState(true);
  const [runtimeCapture, setRuntimeCapture] = useState(true);

  return (
    <>
      <PageHead code="ST·08" title={t("stTitle")} sub={t("stSub")} />
      <div className="grid">
        <div className="card span-6">
          <div className="card-head"><h2>{t("stWsT")}</h2><button className="more">{t("stWsAdd")}</button></div>
          <div className="set-row">
            <span className="ws-dot" />
            <div className="grow">
              <b>Nav2 Navigation Stack</b>
              <span className="mono">~/ros2_ws · ROS 2 Humble · 142 packages</span>
            </div>
            <span className="badge ok plain">{t("stActive")}</span>
          </div>
          <div className="set-row">
            <span className="ws-dot" style={{ background: "var(--ink-3)", boxShadow: "none" }} />
            <div className="grow">
              <b>TurtleBot3 Simulation</b>
              <span className="mono">~/tb3_ws · ROS 2 Humble · 58 packages</span>
            </div>
            <span className="badge neutral plain">{t("stIdle")}</span>
          </div>
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stIfT")}</h2><span className="hint">{t("stIfH")}</span></div>
          <div className="iface-chips">
            {INTERFACES.map((i) => (
              <span className="iface-chip" key={i}>
                {i} <button aria-label={`Remove ${i}`}>×</button>
              </span>
            ))}
            <button className="chip" style={{ borderStyle: "dashed" }}>{t("stIfAdd")}</button>
          </div>
          <p style={{ fontSize: 11.5, color: "var(--ink-3)", margin: "12px 0 0" }}>{t("stIfP")}</p>
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stBaseT")}</h2></div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th>{t("thSnap")}</th><th>{t("thDate")}</th>
                  <th className="num">{t("thPkg2")}</th><th className="num">Δ {t("thFind")}</th><th></th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="mono">baseline-47</td><td>2026-06-02</td>
                  <td className="num">139</td><td className="num" style={{ color: "var(--good)" }}>—</td>
                  <td><span className="badge ok plain">{t("stPinned")}</span></td>
                </tr>
                <tr>
                  <td className="mono">scan-51</td><td>2026-07-04</td>
                  <td className="num">141</td><td className="num" style={{ color: "var(--crit)" }}>+6</td>
                  <td></td>
                </tr>
                <tr>
                  <td className="mono">scan-52</td><td>2026-07-11</td>
                  <td className="num">142</td><td className="num" style={{ color: "var(--good)" }}>−8</td>
                  <td><span className="badge neutral plain">{t("stLatest")}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stAppT")}</h2></div>
          <div className="set-row">
            <div className="grow"><b>{t("stDarkT")}</b><span>{t("stDarkP")}</span></div>
            <Toggle pressed={theme === "dark"} onClick={toggle} label="Dark theme" />
          </div>
          <div className="set-row">
            <div className="grow">
              <b>{t("stScanT")}</b>
              <span>{t("stScanP")} <span className="mono">colcon build</span></span>
            </div>
            <Toggle pressed={autoRescan} onClick={() => setAutoRescan(!autoRescan)} label="Auto re-scan" />
          </div>
          <div className="set-row">
            <div className="grow"><b>{t("stRtT")}</b><span>{t("stRtP")}</span></div>
            <Toggle pressed={runtimeCapture} onClick={() => setRuntimeCapture(!runtimeCapture)} label="Runtime evidence" />
          </div>
        </div>
      </div>
    </>
  );
}
