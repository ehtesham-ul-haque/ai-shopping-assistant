const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type ToolTrace = {
  name: string;
  arguments: Record<string, unknown>;
  result_summary: string;
};

export type Source = {
  type: "product" | "chunk" | string;
  id: number;
  name?: string;
  product_id?: number;
  source?: string;
  score?: number;
};

export type SearchHit = {
  id: number;
  product_id: number;
  source: string;
  content: string;
  product_name: string;
  price: number;
  image_url?: string | null;
  score?: number;
};

export type SearchResponse = {
  query: string;
  results: SearchHit[];
};

export async function searchKeyword(query: string, topK = 6): Promise<SearchResponse> {
  const res = await fetch(`${API_BASE}/api/search/keyword`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) throw new Error(`Keyword search failed: ${res.status}`);
  return res.json();
}

export async function searchSemantic(query: string, topK = 6): Promise<SearchResponse> {
  const res = await fetch(`${API_BASE}/api/search/semantic`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) throw new Error(`Semantic search failed: ${res.status}`);
  return res.json();
}

export type ChatResponse = {
  session_id: string;
  answer: string;
  tools_used: ToolTrace[];
  sources: Source[];
};

export type ChatMessageRecord = {
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  tool_calls: ToolTrace[] | null;
  sources: Source[] | null;
  created_at: string;
};

export async function sendChatMessage(
  message: string,
  sessionId: string | null
): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!res.ok) {
    throw new Error(`Chat request failed: ${res.status}`);
  }
  return res.json();
}

export type VisionAnalysis = {
  category: string;
  product_type?: string | null;
  brand_guess?: string | null;
  colors?: string[];
  materials?: string[];
  attributes?: string[];
  search_phrase?: string;
  confidence?: number;
};

export type VisionMatch = {
  id: number;
  product_id: number;
  product_name: string;
  source: string;
  content: string;
  price: number;
  image_url?: string | null;
  score: number;
};

export type VisionSearchResponse = {
  analysis: VisionAnalysis;
  matches: VisionMatch[];
};

export async function searchByImage(file: File): Promise<VisionSearchResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/vision/search`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    throw new Error(`Vision search failed: ${res.status}`);
  }
  return res.json();
}

export type CostRow = {
  purpose: string;
  model: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  avg_latency_ms: number | null;
  estimated_usd_prompt_only: number | null;
};

export type CostSummary = {
  by_purpose: CostRow[];
  totals: {
    calls: number;
    prompt_tokens: number;
    completion_tokens: number;
    estimated_usd_prompt_only: number;
  };
  note: string;
};

export async function fetchCostSummary(): Promise<CostSummary> {
  const res = await fetch(`${API_BASE}/api/costs`, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Failed to load costs: ${res.status}`);
  }
  return res.json();
}

export type Product = {
  id: number;
  sku: string;
  name: string;
  price: number;
  discount_pct: number;
  stock: number;
  rating: number | null;
  category: string | null;
  brand: string | null;
  image_url: string | null;
  specs: Record<string, unknown>;
};

export type ProductDetail = Product & {
  review_count: number;
  is_active: boolean;
};

export async function fetchProduct(id: number): Promise<ProductDetail> {
  const res = await fetch(`${API_BASE}/api/products/${id}`, { cache: "no-store" });
  if (res.status === 404) {
    throw new Error("not_found");
  }
  if (!res.ok) {
    throw new Error(`Failed to load product: ${res.status}`);
  }
  return res.json();
}

export type ReviewSummary = {
  product_id: number;
  review_count: number;
  avg_rating: number | null;
  summary: string;
  batches: number;
};

export async function fetchReviewSummary(id: number): Promise<ReviewSummary> {
  const res = await fetch(`${API_BASE}/api/products/${id}/review-summary`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to load review summary: ${res.status}`);
  }
  return res.json();
}

export type ProductFilters = {
  category?: string;
  brand?: string;
  min_price?: number;
  max_price?: number;
  in_stock_only?: boolean;
};

export async function fetchProducts(filters: ProductFilters = {}): Promise<Product[]> {
  const params = new URLSearchParams({ limit: "100" });
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "" && value !== false) {
      params.set(key, String(value));
    }
  }
  const res = await fetch(`${API_BASE}/api/products?${params.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to load products: ${res.status}`);
  }
  return res.json();
}

export type CompareResult = {
  products: { id: number; name: string }[];
  table: Record<string, string | number>[];
  error?: string;
};

export async function compareProducts(ids: number[]): Promise<CompareResult> {
  const res = await fetch(`${API_BASE}/api/products/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(ids),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `Compare failed: ${res.status}`);
  }
  return res.json();
}

export async function fetchSessionHistory(
  sessionId: string
): Promise<ChatMessageRecord[]> {
  const res = await fetch(`${API_BASE}/api/chat/sessions/${sessionId}/messages`);
  if (res.status === 404) return [];
  if (!res.ok) {
    throw new Error(`Failed to load history: ${res.status}`);
  }
  return res.json();
}
