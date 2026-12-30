import type { Metadata, Viewport } from "next";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
import { Footer, Header } from "@/components/SiteChrome";
import { Offline } from "@/components/Offline";
import { NewVersion } from "@/components/NewVersion";
import { Opening } from "@/components/Opening";
import { OPENING_SCRIPT } from "@/lib/opening";

// Only this site may be contacted. No outside scripts, fonts, maps or trackers.
const CSP = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'none'",
].join("; ");

export const metadata: Metadata = {
  title: "Ground Truth: what's in your water, air and ground",
  description:
    "A free, private, plain-language report on your water, air, nearby factories and cleanup sites, lead in older homes, heat and flooding. No ads, no tracking, no account.",
  robots: { index: true, follow: true },
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg" },
  referrer: "no-referrer",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#14532d",
};

// Set light or dark before the page draws, so it doesn't flash. A choice made
// with the button wins; otherwise the phone's own setting.
const THEME_SCRIPT = `try{var t=localStorage.getItem("gt-theme");if(t!=="dark"&&t!=="light")t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";document.documentElement.dataset.theme=t}catch(e){}`;

// data-version: scripts/stamp-sw.mjs puts the build's version there.
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
        <script dangerouslySetInnerHTML={{ __html: OPENING_SCRIPT }} />
        {process.env.NODE_ENV === "production" && <meta httpEquiv="Content-Security-Policy" content={CSP} />}
      </head>
      <body data-version="gt-version-dev" className="min-h-screen flex flex-col">
        <LangProvider>
          <NewVersion />
          <Header />
          <main id="main" tabIndex={-1} className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">{children}</main>
          <Footer />
          <Offline />
          <Opening />
        </LangProvider>
      </body>
    </html>
  );
}
