import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";

export default function 冻结台() {
  const [台, set台] = useState(null);
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");
  const [动作, set动作] = useState("冻结");
  const [选中键, set选中键] = useState("");

  const reload = () => {
    取("/冻结台").then(set台).catch((e) => setErr(String(e.message || e)));
    取("/冻结台/核证").then(set核).catch(() => {});
  };
  useEffect(() => { reload(); }, []);

  const 拨 = () => {
    setErr("");
    递("/冻结台/拨杆", { 总线键: 选中键, 动作 })
      .then(() => reload())
      .catch((e) => { setErr(String(e.message || e)); });
  };

  const 总线 = 台?.总线 || [];
  useEffect(() => {
    if (!选中键 && 总线.length) set选中键(总线[0].总线键);
  }, [总线, 选中键]);

  return (
    <div>
      {/* 页眉「维护窗」三字只读，禁止滑杆偷改冻结顶替蓝徽。 */}
      <p className="维护窗页眉" aria-readonly="true">维护窗</p>
      <h1 className="题">冻结台</h1>
      <p className="述">
        维护窗内打亮蓝徽即冻结：蓝徽与冻结证据同笔，窗内开写回包「总线已冻结」。
        滑杆偷改整忽略；禁用按钮不算冻结证。
      </p>

      {err && <pre className="码">{err}</pre>}

      <div className="行">
        <select value={选中键} onChange={(e) => set选中键(e.target.value)} className="选">
          {总线.map((b) => (
            <option key={b.总线键} value={b.总线键}>{b.总线键}</option>
          ))}
        </select>
        <button className="主钮" onClick={拨}>{动作}拨杆</button>
        <button className="次" onClick={() => set动作(动作 === "冻结" ? "解冻" : "冻结")}>
          切到{动作 === "冻结" ? "解冻" : "冻结"}
        </button>
        {/* 滑杆偷改冻结：整忽略，徽章与世代不动。 */}
        <button
          className="次"
          onClick={() => 递("/冻结台/拨杆", { 总线键: 选中键, 动作: "滑杆偷改" }).then(reload)}
          title="滑杆改冻结整忽略"
        >
          滑杆偷改
        </button>
        <button className="次" onClick={reload}>刷新</button>
      </div>

      <div className="冻灯排">
        {总线.map((b) => (
          <div key={b.总线键} className="冻灯卡">
            <div className="冻灯键">{b.总线键}</div>
            <div className="冻灯条">
              <span className={b.徽章灯 === "蓝" ? "徽章蓝" : "徽章灭"}>
                {b.徽章灯 === "蓝" ? "蓝徽已亮" : "徽章灭"}
              </span>
              <span className={b.占用灯 === "占用" ? "占用红" : "占用青"}>
                占用灯 · {b.占用灯}
              </span>
            </div>
            <div className={b.可开灯 === "红" ? "可开红" : "可开绿"}>
              可开灯 · {b.可开灯}
            </div>
            <div className="冻灯小">
              冻结世代 {b.冻结世代} · 冻结证 {b.有冻结证 ? "有" : "缺"}
            </div>
          </div>
        ))}
      </div>

      {核 && (
        <>
          {/* 冻结核证核对位与「总线已冻结」错码同屏。 */}
          <p className={核.核对位 ? "通" : "断"}>
            {核.核对位 ? "冻结核对位通过" : "冻结核对位失败"} · 错码 {核.错码}
          </p>
          <div className="格">
            <div className="格项"><b>{核.冻结徽章数}</b><span>冻结徽章数</span></div>
            <div className="格项"><b>{核.开会话数}</b><span>开会话数</span></div>
            <div className="格项"><b>{核.冻结证数}</b><span>冻结证数</span></div>
          </div>
          {!!核.问题?.length && <pre className="码">{核.问题.join("\n")}</pre>}
        </>
      )}
    </div>
  );
}
