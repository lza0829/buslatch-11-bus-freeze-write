import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 冲突账() {
  const [rows, setRows] = useState([]);
  useEffect(() => { 取("/冲突账").then(setRows); }, []);
  return (
    <div>
      <h1 className="题">冲突账</h1>
      <p className="述">争线失败闭落账。败方会话与胜出租约可回翻。</p>
      <p className="述">冻结窗内开写的错码固定为「总线已冻结」，不借用拨出审计灯字段。</p>
      <Table rows={rows} />
    </div>
  );
}
