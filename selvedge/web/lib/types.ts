export type Product = {
  asin: string;
  title: string;
  brand: string;
  category: string;
  price: number;
  image_url: string;
  description: string;
};

export type ProductList = {
  items: Product[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
  query: string | null;
  category: string | null;
  categories: string[];
};

export type TagsComponent = {
  score: number;
  shared_terms: string[];
};

export type CoComponent = {
  score: number;
  co_reviewers: number;
  lift: number | null;
};

export type PriceComponent = {
  score: number;
  price_a: number | null;
  price_b: number | null;
};

export type Recommendation = {
  asin: string;
  title: string;
  image_url: string;
  price: number;
  score: number;
  components: {
    tags: TagsComponent;
    co: CoComponent;
    price: PriceComponent;
  };
  source: "neighbor" | "popular_fallback";
  note: string | null;
};

export type RecommendationResponse = {
  asin: string;
  items: Recommendation[];
  weights: { tags: number; co: number; price: number };
};

export type Weights = {
  tags: number;
  co: number;
  price: number;
};
