import { ScienceIndex } from "@/components/ScienceIndex";
import { allCards, allCardsEs } from "@/lib/cards-server";

export const metadata = { title: "The science behind Ground Truth" };

const brief = ({ id, name, category, what_it_is }: ReturnType<typeof allCards>[number]) => ({ id, name, category, what_it_is });

export default function SciencePage() {
  return <ScienceIndex cards={{ en: allCards().map(brief), es: allCardsEs().map(brief) }} />;
}
