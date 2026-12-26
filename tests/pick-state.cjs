// For the page tests: the states on the first page, whichever way it offers them. Finder.tsx shows a button for each while there
// are five or fewer, and a list from six on.
const buttons = (d) => [...d.querySelectorAll('input[name="gt-state"]')];
const list = (d) => d.getElementById("gt-state");

/** What a person can choose from: the codes and the names, in the order shown, and what is picked now ("" for none). */
function choices(d) {
  const b = buttons(d), s = list(d);
  if (b.length && s) throw new Error("the page shows both buttons and a list of states");
  if (b.length) return { as: "buttons", codes: b.map((x) => x.value), names: b.map((x) => x.closest("label").textContent.trim()), now: b.find((x) => x.checked)?.value ?? "" };
  if (!s) throw new Error("the page offers no states: no buttons and no list");
  const o = [...s.options].filter((x) => x.value);
  return { as: "list", codes: o.map((x) => x.value), names: o.map((x) => x.textContent.trim()), now: s.value };
}

/** Picks one as a person would. The list waits half a second before it loads, so arrow keys can pass over other states. */
function pick(w, d, code) {
  if (!choices(d).codes.includes(code)) throw new Error(`${code} isn't among the states on the page`);
  const b = buttons(d).find((x) => x.value === code);
  if (b) return b.click();
  const s = list(d);
  Object.getOwnPropertyDescriptor(w.HTMLSelectElement.prototype, "value").set.call(s, code);
  s.dispatchEvent(new w.Event("change", { bubbles: true }));
}
module.exports = { choices, pick };
