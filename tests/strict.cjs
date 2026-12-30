// The page tests print what they saw, one line each. Loaded first, this makes a test FAIL when a line has a false in it, a page error, or something missing.
// KNOWN holds the lines where a false is the right answer for that place: the test asks every place the same questions. An entry names the only questions that may
// come out false there. Any other false on the line, or a new line with one, fails. Add an entry only with the reason, and never to get a new state through.
const path = require("path");
const file = path.basename(require.main.filename);
const NO_OSAGE = "the note about Osage County is only for a ZIP code all inside it", NO_TAR = "Tar Creek and its mine waste are in Ottawa County", NO_LIST = "only Alaska has a list of notices that the report names by date";
const KNOWN = [
  { file: "smoke.cjs", line: /^banner:/, may: ["banner"], why: "the banner says that the data is a sample, and the built site has real data" },
  { file: "smoke.cjs", line: /^report:/, may: ["lead action"], why: "no lead was found in El Paso's newest tests, so 79936 doesn't get the advice on lead filters" },
  { file: "smoke-states.cjs", line: /^typed 87420 /, may: ["fire"], why: "no wildfire of 300 acres or more is on record there" },
  { file: "smoke-states.cjs", line: /^typed 88220 /, may: ["Navajo land", "by community", "overseer", "fire"], why: "Carlsbad isn't on Navajo land, and no wildfire of 300 acres or more is on record there" },
  { file: "smoke-states.cjs", line: /^typed 88345 /, may: ["Navajo land", "by community", "overseer"], why: "Ruidoso isn't on Navajo land" },
  { file: "smoke-states.cjs", line: /^typed 74354 /, may: ["Osage note"], why: `Miami is in Ottawa County: ${NO_OSAGE}` },
  { file: "smoke-states.cjs", line: /^typed 74056 /, may: ["Tar Creek note", "mine waste list", "wells not plugged", "DEQ number"], why: `${NO_TAR}; the state keeps no well list for Osage County; no factory is near, so the number for smells isn't there` },
  { file: "smoke-states.cjs", line: /^typed 73069 /, may: ["tribal land named", "Tar Creek note", "mine waste list", "Osage note"], why: `Norman's ZIP code has no tribal land in our file; ${NO_TAR}; ${NO_OSAGE}` },
  { file: "smoke-states.cjs", line: /^typed 74003 /, may: ["Tar Creek note", "mine waste list", "Osage note"], why: `${NO_TAR}; ${NO_OSAGE}, and Bartlesville is only partly in it` },
  { file: "smoke-states.cjs", line: /^typed 74022 /, may: ["Tar Creek note", "mine waste list", "Osage note", "DEQ number"], why: `${NO_TAR}; ${NO_OSAGE}, and this one is only partly in it; no factory is near, so the number for smells isn't there` },
  { file: "smoke-states.cjs", line: /^typed (99559|99762) /, may: ["old mines"], why: "the question is about Arizona's uranium mines" },
  { file: "smoke-states.cjs", line: /^typed 99705 /, may: ["state notice", "tribal land named", "old mines", "no air number"], why: "North Pole has no open notice, tribal land or uranium mine, and it does have a yearly air number" },
  { file: "smoke-states.cjs", line: /^typed (86045|86033) /, may: ["state notice", "state phone"], why: `${NO_LIST}; on Navajo land the report gives the Navajo Nation's numbers in place of the state's` },
  { file: "smoke-states.cjs", line: /^typed (86515|85009|85541) /, may: ["state notice"], why: NO_LIST },
];
const bad = [], used = new Set();
const log = console.log.bind(console), exit = process.exit.bind(process);
console.log = (...x) => {
  log(...x);
  const line = x.map(String).join(" ");
  const off = [...line.matchAll(/([^|:>\n]*(?::[^|:>\n]*)?):\s*(?:false|undefined|NONE)\b/g)].map((m) => m[1].trim());
  const wrong = off.length > 0 || /\b(?:false|undefined|NONE|NO REPORT)\b/.test(line) || /errors(?: \w+)?: (?!none)\S/.test(line);
  if (!wrong) return;
  const k = KNOWN.findIndex((q) => q.file === file && q.line.test(line));
  if (k >= 0 && off.length && off.every((o) => KNOWN[k].may.includes(o)) && line.match(/\b(?:false|undefined|NONE)\b/g).length === off.length && !/errors(?: \w+)?: (?!none)\S/.test(line)) used.add(k);
  else bad.push(line.slice(0, 600));
};
process.exit = (code) => {
  log(bad.length ? `FAIL ${file}: ${bad.length} line(s) not as they should be\n  ${bad.join("\n  ")}` : `PASS ${file}${used.size ? `, with ${used.size} known kind(s) of line explained in tests/strict.cjs` : ""}`);
  exit(code || (bad.length ? 1 : 0));
};
