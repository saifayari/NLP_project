import Link from "next/link";
import { notFound } from "next/navigation";
import { RecommendationPanel } from "@/components/RecommendationPanel";
import { ApiError, getProduct, getRecommendations } from "@/lib/api";
import { formatPrice } from "@/lib/format";
import type { Product, RecommendationResponse, Weights } from "@/lib/types";

export const dynamic = "force-dynamic";

const DEFAULT_WEIGHTS: Weights = { tags: 1, co: 8, price: 1 };

type PageProps = { params: Promise<{ asin: string }> };

export default async function ProductPage({ params }: PageProps) {
  const { asin } = await params;
  let product: Product | null = null;
  let recommendations: RecommendationResponse | null = null;
  let error: string | null = null;

  try {
    [product, recommendations] = await Promise.all([
      getProduct(asin),
      getRecommendations(asin, DEFAULT_WEIGHTS),
    ]);
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 404) notFound();
    error = cause instanceof Error ? cause.message : "This product is unavailable.";
  }

  if (error || !product || !recommendations) {
    return (
      <div className="card mx-auto max-w-2xl rounded-sm p-8">
        <p className="text-xs uppercase tracking-[0.2em] text-red-thread">Error</p>
        <h1 className="serif mt-2 text-3xl text-ink">This piece is off the shelf</h1>
        <p className="mt-3 text-sm text-muted">{error ?? "Unknown error."}</p>
        <Link
          href="/"
          className="mt-6 inline-block rounded-sm border border-line px-4 py-2 text-sm hover:border-ink focus-ring"
        >
          Back to the catalog
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-12">
      <nav aria-label="Breadcrumb" className="text-xs text-muted">
        <ol className="flex flex-wrap items-center gap-2">
          <li>
            <Link href="/" className="hover:text-ink">
              Catalog
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li>
            <Link
              href={`/?category=${encodeURIComponent(product.category)}`}
              className="hover:text-ink"
            >
              {product.category}
            </Link>
          </li>
          <li aria-hidden>/</li>
          <li className="text-ink">{product.asin}</li>
        </ol>
      </nav>

      <article className="grid gap-8 border-b border-line pb-12 md:grid-cols-[0.95fr_1.05fr] md:gap-12">
        <div className="product-image relative aspect-[4/5] overflow-hidden rounded-sm border border-line md:sticky md:top-24 md:self-start">
          <span className="selvedge-rule absolute inset-y-0 left-0 z-10 w-0.5" aria-hidden />
          <img
            src={product.image_url}
            alt={product.title}
            className="h-full w-full object-contain p-6"
          />
        </div>
        <div className="flex flex-col justify-center gap-6">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-red-thread">
              {product.brand || "Independent maker"}
            </p>
            <h1 className="serif mt-3 text-4xl leading-[1.08] tracking-tight text-ink sm:text-5xl">
              {product.title}
            </h1>
          </div>
          <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1 border-y border-line py-4">
            <p className="serif text-2xl text-ink">{formatPrice(product.price)}</p>
            <p className="text-sm text-muted">{product.category}</p>
          </div>
          <p className="max-w-prose text-base leading-relaxed text-muted">
            {product.description ||
              "The dataset has no long description for this piece. Its title, brand and category still drive the similar-traits signal."}
          </p>
          <p className="text-xs uppercase tracking-[0.16em] text-muted">
            ASIN {product.asin}
          </p>
        </div>
      </article>

      <RecommendationPanel
        asin={product.asin}
        initial={recommendations}
        initialWeights={recommendations.weights}
      />
    </div>
  );
}
