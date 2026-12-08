import Link from "next/link";
import { formatPrice } from "@/lib/format";
import type { Product } from "@/lib/types";

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link
      href={`/product/${product.asin}`}
      className="group flex flex-col overflow-hidden rounded-sm border border-line bg-paper-raised/70 transition-transform duration-200 hover:-translate-y-0.5 focus-ring"
    >
      <div className="product-image aspect-[4/5] overflow-hidden">
        {/* Remote Amazon image URLs are reported in docs/data-notes.md. */}
        <img
          src={product.image_url}
          alt={product.title}
          loading="lazy"
          className="h-full w-full object-contain p-4 transition-transform duration-300 group-hover:scale-[1.02]"
        />
      </div>
      <div className="flex flex-1 flex-col gap-2 border-t border-line p-4">
        <p className="text-[10px] uppercase tracking-[0.18em] text-muted">
          {product.category}
        </p>
        <h2 className="serif line-clamp-2 text-lg leading-snug text-ink">
          {product.title}
        </h2>
        <div className="mt-auto flex items-center justify-between gap-3 pt-2">
          <span className="text-sm text-muted">{product.brand}</span>
          <span className="text-sm font-medium text-ink">
            {formatPrice(product.price)}
          </span>
        </div>
      </div>
    </Link>
  );
}
