"use client";

import { useEffect, useRef, useState } from "react";
import { getClientRecommendations } from "@/lib/api";
import { formatPrice } from "@/lib/format";
import type {
  Recommendation,
  RecommendationResponse,
  Weights,
} from "@/lib/types";

const COMPONENTS = [
  { key: "tags", label: "Similar traits" },
  { key: "co", label: "Bought together" },
  { key: "price", label: "Price closeness" },
] as const;

type ComponentKey = (typeof COMPONENTS)[number]["key"];

function percent(score: number): number {
  return Math.round(Math.max(0, Math.min(1, score)) * 100);
}

function ScoreBar({
  label,
  score,
  tone,
}: {
  label: string;
  score: number;
  tone: string;
}) {
  const value = percent(score);
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2 text-[11px] uppercase tracking-[0.12em] text-muted">
        <span>{label}</span>
        <span className="tabular-nums text-ink">{value}%</span>
      </div>
      <div
        role="progressbar"
        aria-label={`${label} score`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value}
        className="h-1.5 overflow-hidden rounded-full bg-line/70"
      >
        <div
          className={`h-full rounded-full ${tone} transition-[width] duration-300`}
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  );
}

function evidenceFor(item: Recommendation, key: ComponentKey): string {
  if (key === "tags") {
    const terms = item.components.tags.shared_terms;
    return terms.length
      ? `Shared terms: ${terms.slice(0, 4).join(", ")}.`
      : "No strong shared title or description terms.";
  }
  if (key === "co") {
    const count = item.components.co.co_reviewers;
    const lift = item.components.co.lift;
    if (!count) return "No shared shoppers in this subset.";
    return `${count.toLocaleString()} shoppers reviewed both${
      lift != null ? ` · ${lift.toFixed(1)}× lift` : ""
    }.`;
  }
  const { price_a, price_b } = item.components.price;
  if (price_a == null || price_b == null) return "Price evidence unavailable.";
  return `${formatPrice(price_a)} vs ${formatPrice(price_b)}.`;
}

function RecommendationCard({ item }: { item: Recommendation }) {
  const tones: Record<ComponentKey, string> = {
    tags: "bg-indigo",
    co: "bg-red-thread",
    price: "bg-ink/55",
  };
  return (
    <article className="card flex h-full flex-col rounded-sm p-3">
      <div className="product-image aspect-square overflow-hidden rounded-sm">
        <img
          src={item.image_url}
          alt={item.title}
          loading="lazy"
          className="h-full w-full object-contain p-2"
        />
      </div>
      <div className="mt-3 flex flex-1 flex-col gap-3">
        <div>
          <h3 className="serif line-clamp-2 text-base leading-snug text-ink">
            {item.title}
          </h3>
          <p className="mt-1 text-xs text-muted">{formatPrice(item.price)}</p>
        </div>
        <div className="flex items-baseline gap-2">
          <span className="serif text-3xl leading-none text-ink">
            {percent(item.score)}%
          </span>
          <span className="text-[10px] uppercase tracking-[0.16em] text-muted">
            match
          </span>
        </div>
        {item.note ? (
          <p className="rounded-sm bg-indigo-soft px-2 py-1.5 text-[11px] leading-snug text-ink">
            {item.note}
          </p>
        ) : null}
        <div className="space-y-3">
          {COMPONENTS.map((component) => (
            <div key={component.key} className="space-y-1">
              <ScoreBar
                label={component.label}
                score={item.components[component.key].score}
                tone={tones[component.key]}
              />
              <p className="text-[11px] leading-snug text-muted">
                {evidenceFor(item, component.key)}
              </p>
            </div>
          ))}
        </div>
      </div>
    </article>
  );
}

function SkeletonCard() {
  return (
    <div className="card animate-pulse rounded-sm p-3" aria-hidden>
      <div className="aspect-square rounded-sm bg-line/60" />
      <div className="mt-3 h-4 w-4/5 rounded bg-line/60" />
      <div className="mt-2 h-3 w-1/3 rounded bg-line/50" />
      <div className="mt-5 h-7 w-1/2 rounded bg-line/60" />
      <div className="mt-4 space-y-2">
        <div className="h-2 rounded bg-line/60" />
        <div className="h-2 rounded bg-line/50" />
        <div className="h-2 rounded bg-line/40" />
      </div>
    </div>
  );
}

export function RecommendationPanel({
  asin,
  initial,
  initialWeights,
}: {
  asin: string;
  initial: RecommendationResponse;
  initialWeights: Weights;
}) {
  const [weights, setWeights] = useState<Weights>(initialWeights);
  const [data, setData] = useState<RecommendationResponse>(initial);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const firstRun = useRef(true);

  useEffect(() => {
    if (firstRun.current) {
      firstRun.current = false;
      return;
    }
    if (weights.tags + weights.co + weights.price <= 0) {
      setError("Choose at least one signal to rank recommendations.");
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const next = await getClientRecommendations(
          asin,
          weights,
          4,
          controller.signal,
        );
        setData(next);
      } catch (cause) {
        if (controller.signal.aborted) return;
        setError(
          cause instanceof Error
            ? cause.message
            : "Recommendations could not be loaded.",
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 150);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [asin, weights]);

  function update(key: keyof Weights, value: number) {
    setWeights((current) => ({ ...current, [key]: value }));
  }

  return (
    <section aria-labelledby="recommendations-heading" className="space-y-6">
      <div className="flex flex-col gap-2 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-red-thread">
            The reasoning
          </p>
          <h2 id="recommendations-heading" className="serif mt-1 text-3xl text-ink">
            Four nearest pieces
          </h2>
        </div>
        <p className="max-w-md text-sm leading-relaxed text-muted">
          Drag a weight to zero to remove that signal. The percentage, bars and
          evidence all come from the same returned calculation.
        </p>
      </div>

      <div className="grid gap-5 rounded-sm border border-line bg-paper-raised/60 p-4 sm:p-5 lg:grid-cols-3">
        {COMPONENTS.map((component) => (
          <label key={component.key} className="flex flex-col gap-2 text-sm">
            <span className="flex items-baseline justify-between gap-3">
              <span className="font-medium text-ink">{component.label}</span>
              <span className="tabular-nums text-muted">
                {weights[component.key]}
              </span>
            </span>
            <input
              type="range"
              min={0}
              max={10}
              step={1}
              value={weights[component.key]}
              onChange={(event) =>
                update(component.key, Number(event.target.value))
              }
              aria-label={`${component.label} weight`}
              className="h-2 w-full cursor-pointer"
            />
          </label>
        ))}
      </div>

      <div aria-live="polite" className="min-h-6 text-sm">
        {loading ? <span className="text-muted">Re-ranking…</span> : null}
        {error ? (
          <span className="text-red-thread" role="alert">
            {error}
          </span>
        ) : null}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <SkeletonCard key={index} />
          ))}
        </div>
      ) : data.items.length ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {data.items.map((item) => (
            <RecommendationCard key={item.asin} item={item} />
          ))}
        </div>
      ) : (
        <div className="card rounded-sm p-8 text-sm text-muted">
          No recommendations for this item with the current weights.
        </div>
      )}
    </section>
  );
}
