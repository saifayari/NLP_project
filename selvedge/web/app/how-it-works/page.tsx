import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "How it works",
  description:
    "The three signals behind Selvedge recommendations, and why the evidence is the calculation.",
};

const components = [
  {
    number: "01",
    title: "Similar traits",
    text: "We read each product's title, brand, category and description, then turn that text into weighted words and short phrases. Two pieces are close when those fingerprints overlap. The shared terms on a card are the terms that contributed most to that overlap.",
  },
  {
    number: "02",
    title: "Bought together",
    text: "We treat each shopper's reviewed items as a basket. If two pieces keep appearing in the same baskets, they get a high co-purchase score. We count only pairs seen together at least three times, and show both the number of shared shoppers and the lift over chance.",
  },
  {
    number: "03",
    title: "Price closeness",
    text: "Within the same product category, we compare prices: 1 minus the gap divided by the higher price. Two $100 pieces score 1. A $60 and $120 piece score 0.5. Both prices are shown in the evidence.",
  },
];

export default function HowItWorksPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-12">
      <header className="space-y-5 border-b border-line pb-10">
        <p className="text-xs uppercase tracking-[0.24em] text-red-thread">
          No black box
        </p>
        <h1 className="serif text-4xl leading-tight tracking-tight text-ink sm:text-6xl">
          The explanation is the calculation.
        </h1>
        <p className="max-w-2xl text-base leading-relaxed text-muted">
          Selvedge precomputes three item-to-item signals offline. At request
          time it does only one thing: merges the neighbors, multiplies each
          signal by your slider weight, divides by the total weight, and sorts.
          Nothing on the card is written by a separate explanation step.
        </p>
      </header>

      <section aria-labelledby="signals" className="space-y-6">
        <h2 id="signals" className="serif text-3xl text-ink">
          Three signals
        </h2>
        <div className="grid gap-4">
          {components.map((component) => (
            <article
              key={component.number}
              className="grid gap-3 border-b border-line pb-6 sm:grid-cols-[5rem_1fr]"
            >
              <span className="serif text-3xl text-red-thread">
                {component.number}
              </span>
              <div>
                <h3 className="serif text-2xl text-ink">{component.title}</h3>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted">
                  {component.text}
                </p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="formula" className="space-y-4">
        <h2 id="formula" className="serif text-3xl text-ink">
          The weighted sum
        </h2>
        <div className="overflow-x-auto rounded-sm border border-line bg-paper-raised p-5">
          <code className="whitespace-nowrap text-sm text-ink">
            score = (w<sub>traits</sub> × traits + w<sub>bought</sub> × bought +
            w<sub>price</sub> × price) / (w<sub>traits</sub> + w<sub>bought</sub> +
            w<sub>price</sub>)
          </code>
        </div>
        <p className="max-w-2xl text-sm leading-relaxed text-muted">
          A missing component contributes zero. If every weight is zero the API
          rejects the request with a 422. When an item has no co-purchase
          neighbors, the co-purchase weight is left out and the remaining slots
          are filled from popular items in the same category; those cards say so.
        </p>
      </section>

      <section aria-labelledby="reading" className="space-y-3">
        <h2 id="reading" className="serif text-3xl text-ink">
          Reading a card
        </h2>
        <p className="max-w-2xl text-sm leading-relaxed text-muted">
          The large percentage is the weighted score. Each bar is one component
          before weighting, so you can see which signal is carrying the match.
          The sentence under a bar names the evidence attached to that score:
          shared terms, co-reviewers (and lift), or the two prices.
        </p>
      </section>
    </div>
  );
}
