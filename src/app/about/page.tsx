import { About } from "@/components/About";
import { dataSources } from "@/lib/meta-server";
import { STATES } from "@/lib/states";

export const metadata = { title: "About Ground Truth" };

export default function AboutPage() {
  // Sources for every state, each listed once.
  const parts = STATES.map((st) => dataSources(st));
  const seen = new Map(parts.flatMap((p) => p.sources).map((s) => [s.name, s]));
  const sources = [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
  // The first and last of the days most of each state's files carry.
  const days = parts.map((p) => p.built).filter((b): b is string => !!b).sort();
  const built = days.length ? { from: days[0], to: days[days.length - 1] } : null;
  return <About sources={sources} built={built} />;
}
