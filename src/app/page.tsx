import type { Metadata } from "next";
import { Finder } from "@/components/Finder";

// What other apps show when someone shares a link to the front page. The picture is ours, from scripts/link-preview.html, and the page itself never loads it.
const title = "Ground Truth: what's in your water, air and ground";
const description = "Type your ZIP code for a free, plain-English report on the water, air and ground where you live. No ads, no tracking, no account. English and Spanish.";
const picture = { url: "/link-preview.png", width: 1200, height: 630, type: "image/png", alt: "Ground Truth. What's in your water, air and ground? Type your ZIP code. Free. No ads. No tracking. English and Spanish." };

export const metadata: Metadata = {
  metadataBase: new URL("https://ground-truth.onthehousesoftware.com"),
  openGraph: { type: "website", siteName: "Ground Truth", locale: "en_US", url: "/", title, description, images: [picture] },
  twitter: { card: "summary_large_image", title, description, images: [picture] },
};

export default function Home() {
  return <Finder />;
}
