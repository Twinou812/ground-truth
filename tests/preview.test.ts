// The preview other apps show for a link to the front page. Run: npx jiti tests/preview.test.ts
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const page = readFileSync("src/app/page.tsx", "utf8");
for (const u of page.match(/https?:\/\/[^"'`\s]+/g) ?? []) assert.equal(u, "https://ground-truth.onthehousesoftware.com", "only our own site is named");
const [, file, w, h] = /url: "\/([^"]+\.png)", width: (\d+), height: (\d+)/.exec(page)!;
const png = readFileSync(`public/${file}`);
assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [Number(w), Number(h)], "the picture is the size the page says");
// A count of states would go out of date, in the tags and in the picture.
const picture = readFileSync("scripts/link-preview.html", "utf8").replace(/<!--[\s\S]*?-->/g, "");
for (const x of [page, picture]) assert.doesNotMatch(x, /\d+ states/);
console.log("link preview tests passed");
