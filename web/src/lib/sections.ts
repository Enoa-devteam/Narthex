export type Claim = {
  n: number; source_id: string; fragment_id: string; property: string;
  subject: string; value: string; unit: string; when: string; qualifier: string;
};
export type Verdict = { status: string; claims: Claim[]; missing?: string[] };
export type Snapshot = {
  n: number; source_id: string; identity: { language: string };
  fragments: { fragment_id: string; quote: string }[];
};

const labels: Record<string, string> = {
  record: "记录值", family: "元素类别",
  atomic_number: "原子序数", symbol: "化学符号", period: "周期", group: "族号",
  mass: "原子量", density: "密度", date: "日期", use: "用途", name: "名称",
  formula: "化学式", melting_point: "熔点", boiling_point: "沸点",
};

export function sections(content: string, verdict?: Verdict) {
  if (!verdict) return { main: content, heading: "", extra: "", gap: "" };
  const [main, ...rest] = content.split(/^### (?:模型补充（未经馆藏核实）|Model supplement \(unverified\))\s*$/m);
  const gaps = (verdict.missing ?? []).map(k => labels[k] ?? k);
  const heading = verdict.status === "conflict" ? "资料存在分歧"
    : verdict.status === "extract" || verdict.status === "title" ? "馆藏摘录 · 未核实结论"
    : verdict.status === "incomplete" ? "检索未完成"
    : verdict.claims.length ? "馆藏事实" : "证据不足";
  return { main: main.trim(), heading, extra: rest.join("\n").trim(), gap: gaps.join("、") };
}

export function readings(claims: Claim[], evidence: Snapshot[]) {
  return claims.flatMap(c => {
    const page = evidence.find(e => e.n === c.n && e.source_id === c.source_id);
    const quote = page?.fragments.find(f => f.fragment_id === c.fragment_id)?.quote;
    if (!quote) return [];
    const value = c.property === "use" && c.value === "lamp filament" ? "白炽灯灯丝" : c.value;
    const meaning = [c.subject, labels[c.property] ?? c.property, value, c.unit, c.when, c.qualifier].filter(Boolean).join(" ");
    return [{ n: c.n, quote, meaning, translated: /^(en|eng)\b/i.test(page!.identity.language) }];
  });
}
