export type Anchor = {
  page: string; language: string; date: string;
  points: { fragment: string; locator: { kind: string; section?: string[]; table?: number; row?: number; column?: number; paragraph?: number } }[];
};

export function anchorQuery(anchor?: Anchor, index = 0) {
  if (!anchor) return "";
  const params = new URLSearchParams({ nx_source: anchor.page });
  const point = anchor.points[index];
  if (point && point.locator.kind !== "article") params.set("nx_fragment", point.fragment);
  return "?" + params;
}

export function anchorLabel(anchor: Anchor, index = 0) {
  const loc = anchor.points[index]?.locator;
  const label = loc?.kind === "cell" ? "表 " + loc.table + " · 第 " + loc.row + " 行 " + loc.column + " 列"
    : loc?.kind === "paragraph" ? "第 " + loc.paragraph + " 段" : "文章级定位";
  return [...(loc?.section ?? []), label].join(" / ");
}

export function coverage(sources: {anchor?: Anchor}[]) {
  const pages = new Map<string, string>();
  for (const {anchor} of sources) {
    if (anchor?.points.length) pages.set(anchor.page, anchor.language);
  }
  if (!pages.size) return "";
  const langs = Array.from(pages.values());
  const zh = langs.some(x => /^(zho|chi|cmn|zh)\b/i.test(x));
  const en = langs.some(x => /^(eng|en)\b/i.test(x));
  return [zh ? "中文有据" : "缺中文依据", en ? "英文有据" : "缺英文依据", pages.size + " 个不同来源"].join(" · ");
}
