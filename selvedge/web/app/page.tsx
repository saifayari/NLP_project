import Link from "next/link";
import { ProductCard } from "@/components/ProductCard";
import { getProducts } from "@/lib/api";
import type { ProductList } from "@/lib/types";

export const dynamic = "force-dynamic";

type SearchParams = Promise<{
  q?: string;
  category?: string;
  page?: string;
}>;

function pageHref(params: {
  q?: string;
  category?: string;
  page: number;
}): string {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.category) search.set("category", params.category);
  if (params.page > 1) search.set("page", String(params.page));
  const query = search.toString();
  return query ? `/?${query}` : "/";
}

export default async function Home({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const page = Math.max(1, Number(params.page) || 1);
  let data: ProductList | null = null;
  let error: string | null = null;
  try {
    data = await getProducts({
      q: params.q,
      category: params.category,
      page,
    });
  } catch (cause) {
    error = cause instanceof Error ? cause.message : "The catalog is unavailable.";
  }

  return (
    <div className="space-y-10">
      <section className="grid gap-8 border-b border-line pb-10 lg:grid-cols-[1.15fr_0.85fr] lg:items-end">
        <div className="space-y-5">
          <p className="text-xs uppercase tracking-[0.24em] text-red-thread">
            A small denim-minded store
          </p>
          <h1 className="serif max-w-2xl text-4xl leading-[1.05] tracking-tight text-ink sm:text-6xl">
            Cloth with a memory, and recommendations with receipts.
          </h1>
          <p className="max-w-xl text-base leading-relaxed text-muted">
            Every match you see here is the weighted sum of three real signals:
            similar traits, shoppers who bought both, and price closeness. Move
            the weights on a product page and the ranking moves with them.
          </p>
        </div>
        <div className="relative border-l border-line pl-6 text-sm leading-relaxed text-muted">
          <span className="selvedge-rule absolute -left-px top-1 h-16 w-0.5" aria-hidden />
          <p className="serif text-xl text-ink">A note on the shelf</p>
          <p className="mt-2">
            This catalog is a working set drawn from the Amazon Reviews 2023
            Clothing, Shoes &amp; Jewelry data. Prices and images come from the
            dataset, not from a live storefront.
          </p>
        </div>
      </section>

      <section aria-labelledby="catalog-heading" className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="catalog-heading" className="serif text-3xl text-ink">
              The shelf
            </h2>
            <p className="mt-1 text-sm text-muted">
              {data
                ? `${data.total.toLocaleString()} pieces${data.category ? ` in ${data.category}` : ""}`
                : "Catalog"}
            </p>
          </div>
          <form action="/" method="get" className="flex flex-wrap items-end gap-2">
            <label className="flex min-w-48 flex-1 flex-col gap-1 text-xs text-muted">
              Search
              <input
                type="search"
                name="q"
                defaultValue={params.q ?? ""}
                placeholder="denim, boots, silk…"
                className="h-10 rounded-sm border border-line bg-paper-raised px-3 text-sm text-ink placeholder:text-muted/70 focus-ring"
              />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Category
              <select
                name="category"
                defaultValue={params.category ?? ""}
                className="h-10 max-w-56 rounded-sm border border-line bg-paper-raised px-3 text-sm text-ink focus-ring"
              >
                <option value="">All categories</option>
                {(data?.categories ?? []).map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
            </label>
            <button
              type="submit"
              className="h-10 rounded-sm bg-indigo px-5 text-sm font-medium text-paper transition-opacity hover:opacity-90 focus-ring"
            >
              Filter
            </button>
            {(params.q || params.category) && (
              <Link
                href="/"
                className="flex h-10 items-center px-2 text-sm text-muted underline decoration-line underline-offset-4 hover:text-ink focus-ring"
              >
                Clear
              </Link>
            )}
          </form>
        </div>

        {error ? (
          <div className="card rounded-sm p-8">
            <h2 className="serif text-2xl text-ink">The shelf is out of reach</h2>
            <p className="mt-2 max-w-xl text-sm text-muted">{error}</p>
            <p className="mt-3 text-sm text-muted">
              Start the API and reload this page. The expected address is{" "}
              <code className="rounded bg-indigo-soft px-1.5 py-0.5 text-ink">
                http://localhost:8000
              </code>
              .
            </p>
          </div>
        ) : data && data.items.length > 0 ? (
          <>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {data.items.map((product) => (
                <ProductCard key={product.asin} product={product} />
              ))}
            </div>
            <nav
              aria-label="Catalog pages"
              className="flex items-center justify-between border-t border-line pt-5 text-sm"
            >
              <span className="text-muted">
                Page {data.page} of {data.pages}
              </span>
              <div className="flex gap-2">
                {data.page > 1 ? (
                  <Link
                    href={pageHref({
                      q: params.q,
                      category: params.category,
                      page: data.page - 1,
                    })}
                    className="rounded-sm border border-line px-4 py-2 hover:border-ink focus-ring"
                  >
                    Previous
                  </Link>
                ) : null}
                {data.page < data.pages ? (
                  <Link
                    href={pageHref({
                      q: params.q,
                      category: params.category,
                      page: data.page + 1,
                    })}
                    className="rounded-sm border border-line px-4 py-2 hover:border-ink focus-ring"
                  >
                    Next
                  </Link>
                ) : null}
              </div>
            </nav>
          </>
        ) : (
          <div className="card rounded-sm p-10 text-center">
            <p className="serif text-2xl text-ink">Nothing on this rack</p>
            <p className="mt-2 text-sm text-muted">
              Try a broader search or clear the category filter.
            </p>
            <Link
              href="/"
              className="mt-5 inline-block rounded-sm border border-line px-4 py-2 text-sm hover:border-ink focus-ring"
            >
              Show everything
            </Link>
          </div>
        )}
      </section>
    </div>
  );
}
