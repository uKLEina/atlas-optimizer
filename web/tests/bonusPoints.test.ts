import { expect, it } from "vitest";
import { buildBonusPoints, effectiveTotal } from "../src/ui/bonusPoints";
import { loadRawData } from "./helpers/data";

const data = loadRawData();

it("data.json (3.30) にボーナスノードは無い", () => {
  expect(buildBonusPoints(data).size).toBe(0);
});

it("stat テキストからボーナスを抽出する", () => {
  const bonus = buildBonusPoints({
    ...data,
    nodes: {
      ...data.nodes,
      "65225": { ...data.nodes["65225"]!, stats: ["Grants 20 Atlas Passive Skill Points"] },
    },
  });
  expect([...bonus.entries()]).toEqual([["65225", 20]]);
});

it("effectiveTotal: 解に含まれる時だけ予算に加算する", () => {
  const bonus = new Map([["65225", 20]]);
  expect(effectiveTotal(150, bonus, undefined)).toBe(150);
  expect(effectiveTotal(150, bonus, new Set(["29045"]))).toBe(150);
  expect(effectiveTotal(150, bonus, new Set(["29045", "65225"]))).toBe(170);
});
