import type { Metadata } from "next";
import "./globals.css";
import { SiteHeader } from "@/components/SiteHeader";

export const metadata: Metadata = {
  title: {
    default: "Selvedge",
    template: "%s · Selvedge",
  },
  description:
    "A small fashion store with recommendations you can actually inspect.",
};

const themeScript = `(function(){try{var t=localStorage.getItem('selvedge-theme');if(t==='dark'||(!t&&window.matchMedia('(prefers-color-scheme: dark)').matches)){document.documentElement.classList.add('dark')}}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="font-sans antialiased">
        <a
          href="#main-content"
          className="sr-only z-50 rounded-sm bg-indigo px-4 py-2 text-paper focus:not-sr-only focus:absolute focus:left-4 focus:top-4"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main
          id="main-content"
          className="mx-auto w-full max-w-6xl px-4 pb-20 pt-8 sm:px-6 lg:px-8"
        >
          {children}
        </main>
        <footer className="border-t border-line">
          <div className="mx-auto flex w-full max-w-6xl flex-col gap-3 px-4 py-8 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
            <p className="serif text-base text-ink">Selvedge</p>
            <p>
              Recommendations are computed from the Amazon Reviews 2023
              Clothing, Shoes &amp; Jewelry subset.
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
