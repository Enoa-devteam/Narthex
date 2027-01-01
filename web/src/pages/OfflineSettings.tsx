import { Link } from "react-router-dom";
import { useData } from "../lib/live";
import type { Status } from "../lib/api";

export default function OfflineSettings() {
  const status = useData<Status>("/api/status");
  const probe = useData<{ state: string; detail: string; context?: number }>("/api/ai/local");
  const ready = probe.data?.state === "ready";
  return <main className="mx-auto max-w-2xl space-y-6 px-5 py-10">
    <h1 className="text-2xl font-semibold">离线问答设置</h1>
    <section className="card space-y-3 p-5">
      <h2 className="font-semibold">本机模型</h2>
      <p className="break-all">{status.data?.ai_model}</p>
      <p role="status" className={ready ? "text-emerald-600" : "muted"}>
        {ready ? "已就绪" : probe.data || probe.error ? "模型不可用，仍可检索和阅读馆藏" : "正在检查连接…"}
        {probe.data?.context && " · 上下文 " + probe.data.context.toLocaleString()}
      </p>
      {!ready && <p className="muted text-sm">{probe.data?.detail ?? probe.error}</p>}
      <button className="btn" onClick={() => probe.reload()}>重新检查</button>
      <p className="muted text-sm">模型与端口由本机启动配置指定。此处只检查连接，不启动模型或切换服务。</p>
    </section>
    <section className="card space-y-3 p-5 text-sm">
      <h2 className="text-base font-semibold">问答与引用</h2>
      <p>默认仅查本机馆藏。回答跟随提问语言，也可以在问题中指定“用中文回答”。</p>
      <p>提问时可选择单本资料或分类。模型补充仅对当次生效，不能作为馆藏依据。</p>
      <label className="flex items-center gap-2">
        <input type="checkbox" defaultChecked={localStorage.getItem("narthex-readings") === "open"}
          onChange={e => localStorage.setItem("narthex-readings", e.target.checked ? "open" : "closed")} />
        默认展开原文和字段释义
      </label>
    </section>
    <div className="flex gap-3"><Link className="btn btn-primary" to="/ask">馆藏问答</Link><Link className="btn" to="/search">检索原文</Link></div>
  </main>;
}
