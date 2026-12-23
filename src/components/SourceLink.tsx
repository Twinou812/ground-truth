"use client";
import { useLang } from "./LangProvider";

// Turns "PMID:123", "DOI:10.x/y" or a URL into a plain link.
export function sourceHref(s: string) {
  const v = s.trim();
  if (/^pmid:/i.test(v)) return `https://pubmed.ncbi.nlm.nih.gov/${v.replace(/^pmid:\s*/i, "")}/`;
  if (/^doi:/i.test(v)) return `https://doi.org/${v.replace(/^doi:\s*/i, "")}`;
  if (/^https:\/\//i.test(v)) return v;
  return null;
}

export function sourceLabel(s: string) {
  const v = s.trim();
  if (/^pmid:/i.test(v)) return `PubMed ${v.replace(/^pmid:\s*/i, "")}`;
  if (/^doi:/i.test(v)) return `DOI ${v.replace(/^doi:\s*/i, "")}`;
  try {
    const u = new URL(v);
    return u.hostname.replace(/^www\./, "");
  } catch {
    return v;
  }
}

export function SourceLink({ s }: { s: string }) {
  const { t } = useLang();
  const href = sourceHref(s);
  if (!href) return <span>{s}</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="underline decoration-stone-600 underline-offset-2 hover:decoration-stone-900 [overflow-wrap:anywhere]"
    >
      {sourceLabel(s)}
      <span className="sr-only"> {t("new_tab")}</span>
    </a>
  );
}
