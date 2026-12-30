import { notFound } from "next/navigation";
import { CardPage } from "@/components/CardPage";
import { allCards, getCard, getCardEs } from "@/lib/cards-server";

export function generateStaticParams() {
  return allCards().map((c) => ({ id: c.id }));
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const card = getCard(id);
  return { title: card ? `${card.name}: Ground Truth` : "Ground Truth" };
}

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const card = getCard(id);
  if (!card) notFound();
  return <CardPage en={card} es={getCardEs(id)} all={allCards().map((c) => c.id)} />;
}
