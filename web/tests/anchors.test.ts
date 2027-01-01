import assert from "node:assert/strict";
import { test } from "node:test";
import { anchorQuery, coverage } from "../src/lib/anchors.ts";

const anchor = { page:"a", language:"eng", date:"2025",
  points:["a","b"].map(fragment => ({ fragment, locator:{ kind:"cell" } })) };

test("bind the requested occurrence to its fragment", () => {
  assert.equal(anchorQuery(anchor,1), "?nx_source=a&nx_fragment=b");
  assert.equal(anchorQuery({...anchor,points:[]}), "?nx_source=a");
});

test("count supported pages once, even when several fields refer to them", () => {
  assert.equal(coverage([{anchor},{anchor}]), "缺中文依据 · 英文有据 · 1 个不同来源");
  assert.equal(coverage([{anchor},{anchor:{...anchor,page:"b",language:"zho"}}]), "中文有据 · 英文有据 · 2 个不同来源");
  assert.equal(coverage([{anchor:{...anchor,points:[]}}]), "");
});
