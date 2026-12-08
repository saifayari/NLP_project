# Future work

Not part of the first version; recorded so good ideas do not expand the scope.

- **Sentence embeddings + FAISS** for semantic content neighbours instead of
  (or alongside) TF-IDF.
- **Co-occurrence shrinkage** (e.g. Bayesian shrinkage) to stop rare
  three-reviewer pairs from producing high-lift nonsense.
- **Diversity re-ranking** (MMR or category caps) so a product page is not four
  variants from one brand.
- **Image caching.** Download and serve thumbnails from owned storage instead
  of hotlinking Amazon image URLs.
- **Redis cache** for recommendation responses if read volume justifies it.
- **Postgres full-text search** instead of `ILIKE` for the catalog search.
- **Shared rate limiting** across API replicas (Redis or an edge limiter).
- **Better text cleaning** to strip size-chart boilerplate before TF-IDF.
- **User accounts** so "bought together" can use real baskets rather than
  co-reviewing users. This would be a product change, not a small upgrade.
