import assert from "node:assert/strict";
import { test } from "node:test";
import { readings, sections } from "../src/lib/sections.ts";

test("separate an opt-in supplement only for a verified response", () => {
  const text = "证据不足。\n\n### 模型补充（未经馆藏核实）\n\n估计";
  assert.equal(sections(text).main, text);
  assert.deepEqual(sections(text, {status:"insufficient", claims:[], missing:["symbol"]}),
    { heading:"证据不足", main:"证据不足。", gap:"化学符号", extra:"估计" });
});

test("a translated field must resolve to the saved source and fragment", () => {
  const claim = {n:1,subject:"Gold",source_id:"a",fragment_id:"f",property:"symbol",value:"Au",unit:"",when:"",qualifier:""};
  const snap = {n:1,source_id:"a",identity:{language:"eng"},fragments:[{fragment_id:"f",quote:"Symbol | Au"}]};
  assert.deepEqual(readings([claim], [{ ...snap, source_id:"old" }]), []);
  assert.deepEqual(readings([claim], [{ ...snap, fragments:[] }]), []);
  assert.deepEqual(readings([claim],[snap]), [{n:1,quote:"Symbol | Au",meaning:"Gold 化学符号 Au",translated:true}]);
});
