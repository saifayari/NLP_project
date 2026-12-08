import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl py-16 text-center">
      <p className="text-xs uppercase tracking-[0.24em] text-red-thread">
        404 · off the bolt
      </p>
      <h1 className="serif mt-3 text-4xl text-ink">This piece is not here</h1>
      <p className="mt-3 text-sm text-muted">
        The ASIN may not be in the current working set.
      </p>
      <Link
        href="/"
        className="mt-6 inline-block rounded-sm border border-line px-4 py-2 text-sm hover:border-ink focus-ring"
      >
        Back to the catalog
      </Link>
    </div>
  );
}
