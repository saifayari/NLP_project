import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-paper/85 backdrop-blur">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-6 px-4 py-4 sm:px-6 lg:px-8">
        <Link href="/" className="group flex items-center gap-3">
          <span className="serif text-2xl tracking-tight text-ink">Selvedge</span>
          <span className="hidden h-5 w-px bg-red-thread sm:block" aria-hidden />
          <span className="hidden text-[11px] uppercase tracking-[0.2em] text-muted sm:block">
            Cloth with a memory
          </span>
        </Link>
        <nav
          aria-label="Main navigation"
          className="flex items-center gap-4 text-sm"
        >
          <Link
            href="/how-it-works"
            className="text-muted transition-colors hover:text-ink focus-ring rounded-sm"
          >
            How it works
          </Link>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  );
}
