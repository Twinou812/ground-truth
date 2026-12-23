// Helpers for reading the report aloud with the device's own voice.

/** True when a voice's language tag is this language: "es", "es-MX", "es_US", "spa" all count as Spanish. */
export function voiceMatches(tag: string, lang: "en" | "es") {
  const t = tag.toLowerCase().replace(/_/g, "-");
  const three = lang === "es" ? "spa" : "eng";
  return t === lang || t.startsWith(`${lang}-`) || t === three || t.startsWith(`${three}-`);
}

/** Splits text into sentence-sized pieces. Some voices stop partway through one very long piece. */
export function speechPieces(text: string, max = 220): string[] {
  const out: string[] = [];
  for (const sentence of text.match(/[^.!?…]+[.!?…]+|\S[^.!?…]*$/g) ?? []) {
    let s = sentence.trim();
    while (s.length > max) {
      // Break a long sentence at the last comma or space before the limit.
      const cut = Math.max(s.lastIndexOf(", ", max), s.lastIndexOf(" ", max));
      const at = cut > max / 2 ? cut + 1 : max;
      out.push(s.slice(0, at).trim());
      s = s.slice(at).trim();
    }
    if (s) out.push(s);
  }
  return out;
}
