import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { IconDownload } from "../components/icons";
import { downloadSbom } from "../utils/exportSbom";

export function Reports() {
  const { t } = useI18n();

  return (
    <>
      <PageHead code="RP·06" title={t("rpTitle")} sub={t("rpSub")} />
      <div className="grid">
        <div className="card span-4">
          <div className="card-head"><h2>{t("rpOptT")}</h2></div>
          <div className="form-row">
            <label htmlFor="rWs">{t("rpWs")}</label>
            <select className="select" id="rWs">
              <option>Nav2 Navigation Stack (~/ros2_ws)</option>
              <option>TurtleBot3 Simulation</option>
            </select>
          </div>
          <div className="form-row">
            <label htmlFor="rType">{t("rpType")}</label>
            <select className="select" id="rType">
              <option>{t("rpT1")}</option>
              <option>{t("rpT2")}</option>
              <option>{t("rpT3")}</option>
              <option>{t("rpT4")}</option>
            </select>
          </div>
          <div className="form-row">
            <label htmlFor="rRange">{t("rpRange")}</label>
            <select className="select" id="rRange">
              <option>{t("rpR1")}</option>
              <option>{t("rpR2")}</option>
              <option>{t("rpR3")}</option>
            </select>
          </div>
          <div className="form-row">
            <label>{t("rpInc")}</label>
            <label className="check"><input type="checkbox" defaultChecked /> <span>{t("rpI1")}</span></label>
            <label className="check"><input type="checkbox" defaultChecked /> <span>{t("rpI2")}</span></label>
            <label className="check"><input type="checkbox" defaultChecked /> <span>{t("rpI3")}</span></label>
            <label className="check"><input type="checkbox" /> <span>{t("rpI4")}</span></label>
          </div>
          <div className="form-row">
            <label htmlFor="rDetail">{t("rpDetail")}</label>
            <input type="range" className="range" id="rDetail" min={1} max={3} defaultValue={2} />
            <div className="range-labs"><span>{t("rpD1")}</span><span>{t("rpD2")}</span><span>{t("rpD3")}</span></div>
          </div>
          <button className="btn primary block"><IconDownload />{t("rpGen")}</button>
        </div>

        <div className="span-8">
          <div style={{ display: "flex", gap: 10, justifyContent: "flex-end", marginBottom: 12 }}>
            <button className="btn" onClick={() => downloadSbom()}>{t("sbExport")}</button>
            <button className="btn primary"><IconDownload />{t("rpPdf")}</button>
          </div>
          <div className="paper">
            <div className="paper-head">
              <div>
                <h3>{t("ppTitle")}</h3>
                <div className="p-sub"><span>Nav2 Navigation Stack · ROS 2 Humble · Ubuntu 22.04 · </span>{t("ppGen")}</div>
              </div>
              <div className="p-brand"><i />SWUBOM</div>
            </div>
            <div className="p-sec">{t("ppExecT")}</div>
            <p style={{ margin: 0 }}>{t("ppExecP")}</p>
            <div className="p-stats">
              <div className="p-stat"><b>142</b><span>{t("ppS1")}</span></div>
              <div className="p-stat"><b>134</b><span>{t("ppS2")}</span></div>
              <div className="p-stat"><b>2</b><span>{t("ppS3")}</span></div>
              <div className="p-stat"><b style={{ color: "#2563EB" }}>0.71</b><span>SCTS · {t("good")}</span></div>
            </div>
            <div className="p-sec">{t("ppBarsT")}</div>
            <div className="p-bars">
              <div className="p-bar"><b>12</b><i style={{ height: "14%", background: "#D6336C" }} /></div>
              <div className="p-bar"><b>34</b><i style={{ height: "44%", background: "#9333EA" }} /></div>
              <div className="p-bar"><b>61</b><i style={{ height: "80%", background: "#4056C9" }} /></div>
              <div className="p-bar"><b>27</b><i style={{ height: "35%", background: "#0E8F72" }} /></div>
            </div>
            <div className="p-bar-labs">
              <span>{t("sevC")}</span><span>{t("sevH")}</span><span>{t("sevM")}</span><span>{t("sevL")}</span>
            </div>
            <div className="p-sec">{t("ppTopT")}</div>
            <table>
              <thead>
                <tr>
                  <th>{t("thPkg")}</th><th>CVE</th><th>{t("thSev")}</th>
                  <th>CVSS</th><th>{t("thReach")}</th><th>{t("thFix")}</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>PyYAML 5.3.1</td>
                  <td style={{ fontFamily: "var(--mono)" }}>CVE-2020-14343</td>
                  <td><span className="p-badge" style={{ background: "#FBE2EB", color: "#B01E55" }}>{t("sevCU")}</span></td>
                  <td>9.8</td>
                  <td>{t("ppReach")} → /cmd_vel</td>
                  <td>≥ 5.4</td>
                </tr>
                <tr>
                  <td>numpy 1.21.5</td>
                  <td style={{ fontFamily: "var(--mono)" }}>CVE-2021-34141</td>
                  <td><span className="p-badge" style={{ background: "#F1E4FC", color: "#7A22C4" }}>{t("sevHU")}</span></td>
                  <td>7.4</td>
                  <td>{t("ppReach")} → /cmd_vel</td>
                  <td>≥ 1.22</td>
                </tr>
                <tr>
                  <td>setuptools 59.6.0</td>
                  <td style={{ fontFamily: "var(--mono)" }}>CVE-2022-40897</td>
                  <td><span className="p-badge" style={{ background: "#E3E8FA", color: "#3346A8" }}>{t("sevMU")}</span></td>
                  <td>5.9</td>
                  <td>{t("ppNotReach")}</td>
                  <td>≥ 65.5.1</td>
                </tr>
              </tbody>
            </table>
            <div className="p-foot">
              <span>SWUBOM v1.4 · CycloneDX 1.5 · SPDX-compatible</span>
              <span>{t("ppPage")}</span>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
