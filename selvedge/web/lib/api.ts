import type {
  Product,
  ProductList,
  RecommendationResponse,
  Weights,
} from "./types";

const SERVER_API =
  process.env.API_URL ??
  process.env.NEXT_PUBLIC_API_URL ??
  "http://localhost:8000";

const CLIENT_API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // keep the status-based message
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as T;
}

export async function getProducts(params: {
  q?: string;
  category?: string;
  page?: number;
}): Promise<ProductList> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.category) search.set("category", params.category);
  if (params.page && params.page > 1) search.set("page", String(params.page));
  const response = await fetch(`${SERVER_API}/api/products?${search}`, {
    cache: "no-store",
  });
  return parse<ProductList>(response);
}

export async function getProduct(asin: string): Promise<Product> {
  const response = await fetch(
    `${SERVER_API}/api/products/${encodeURIComponent(asin)}`,
    { cache: "no-store" },
  );
  return parse<Product>(response);
}

export async function getRecommendations(
  asin: string,
  weights: Weights,
  limit = 4,
): Promise<RecommendationResponse> {
  const search = new URLSearchParams({
    w_tags: String(weights.tags),
    w_co: String(weights.co),
    w_price: String(weights.price),
    limit: String(limit),
  });
  const response = await fetch(
    `${SERVER_API}/api/products/${encodeURIComponent(asin)}/recommendations?${search}`,
    { cache: "no-store" },
  );
  return parse<RecommendationResponse>(response);
}

export async function getClientRecommendations(
  asin: string,
  weights: Weights,
  limit = 4,
  signal?: AbortSignal,
): Promise<RecommendationResponse> {
  const search = new URLSearchParams({
    w_tags: String(weights.tags),
    w_co: String(weights.co),
    w_price: String(weights.price),
    limit: String(limit),
  });
  const response = await fetch(
    `${CLIENT_API}/api/products/${encodeURIComponent(asin)}/recommendations?${search}`,
    { signal },
  );
  return parse<RecommendationResponse>(response);
}
