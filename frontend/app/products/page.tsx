"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { fetchProducts, type Product } from "@/lib/api";

const TINTS = ["glass-violet", "glass-teal", "glass-rose", "glass-amber"];
const MAX_COMPARE = 4;

export default function ProductsPage() {
  const router = useRouter();
  const [all, setAll] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [category, setCategory] = useState("");
  const [brand, setBrand] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);

  const [selected, setSelected] = useState<number[]>([]);

  // Load the unfiltered catalogue once — category/brand dropdown options come
  // from it, and filtering itself happens against the live, filtered fetch
  // below so /api/products (pure SQL, no AI — Phase 1) does the real work.
  useEffect(() => {
    fetchProducts()
      .then(setAll)
      .catch(() => setError("Could not load the catalogue."));
  }, []);

  const [results, setResults] = useState<Product[] | null>(null);

  useEffect(() => {
    setLoading(true);
    fetchProducts({
      category: category || undefined,
      brand: brand || undefined,
      max_price: maxPrice ? Number(maxPrice) : undefined,
      in_stock_only: inStockOnly || undefined,
    })
      .then(setResults)
      .catch(() => setError("Could not load the catalogue."))
      .finally(() => setLoading(false));
  }, [category, brand, maxPrice, inStockOnly]);

  const categories = useMemo(
    () => Array.from(new Set(all.map((p) => p.category).filter(Boolean))).sort(),
    [all]
  );
  const brands = useMemo(
    () => Array.from(new Set(all.map((p) => p.brand).filter(Boolean))).sort(),
    [all]
  );

  function toggleSelect(id: number) {
    setSelected((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= MAX_COMPARE) return prev;
      return [...prev, id];
    });
  }

  return (
    <div className="max-w-5xl mx-auto w-full px-4 pt-2 pb-24 space-y-5">
      <header className="glass-rose rounded-3xl px-5 py-4">
        <h1 className="font-semibold text-lg text-rose-950 dark:text-white">Products</h1>
        <p className="text-sm text-rose-950/70 dark:text-white/70">
          Plain SQL filtering — price, brand, category, stock. No AI involved
          (CLAUDE.md RULE 1).
        </p>
      </header>

      <div className="glass rounded-2xl p-4 flex flex-wrap gap-3 items-end">
        <Field label="Category">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-xl bg-white/60 dark:bg-white/10 px-3 py-2 text-sm"
          >
            <option value="">All</option>
            {categories.map((c) => (
              <option key={c} value={c!}>
                {c}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Brand">
          <select
            value={brand}
            onChange={(e) => setBrand(e.target.value)}
            className="rounded-xl bg-white/60 dark:bg-white/10 px-3 py-2 text-sm"
          >
            <option value="">All</option>
            {brands.map((b) => (
              <option key={b} value={b!}>
                {b}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Max price (৳)">
          <input
            type="number"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Any"
            className="w-28 rounded-xl bg-white/60 dark:bg-white/10 px-3 py-2 text-sm"
          />
        </Field>

        <label className="flex items-center gap-2 text-sm pb-2">
          <input
            type="checkbox"
            checked={inStockOnly}
            onChange={(e) => setInStockOnly(e.target.checked)}
          />
          In stock only
        </label>
      </div>

      {error && <p className="text-sm text-red-500">{error}</p>}
      {loading && <p className="text-sm text-neutral-400">Loading…</p>}

      {results && (
        <>
          <p className="text-xs text-neutral-500 dark:text-neutral-400">
            {results.length} product{results.length === 1 ? "" : "s"} · select up to{" "}
            {MAX_COMPARE} to compare
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
            {results.map((p, i) => (
              <ProductCard
                key={p.id}
                product={p}
                tint={TINTS[i % TINTS.length]}
                selected={selected.includes(p.id)}
                onToggle={() => toggleSelect(p.id)}
              />
            ))}
          </div>
        </>
      )}

      {selected.length >= 2 && (
        <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-30">
          <button
            onClick={() => router.push(`/compare?ids=${selected.join(",")}`)}
            className="glossy gradient-primary text-white rounded-full px-6 py-3 text-sm font-medium shadow-lg"
          >
            Compare {selected.length} products
          </button>
        </div>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs text-neutral-500 dark:text-neutral-400">{label}</label>
      {children}
    </div>
  );
}

function ProductCard({
  product,
  tint,
  selected,
  onToggle,
}: {
  product: Product;
  tint: string;
  selected: boolean;
  onToggle: () => void;
}) {
  const discounted =
    product.discount_pct > 0
      ? Math.round(product.price * (1 - product.discount_pct / 100))
      : product.price;

  return (
    <div
      className={`${tint} rounded-2xl p-4 flex flex-col gap-3 cursor-pointer transition-transform hover:-translate-y-0.5 ${
        selected ? "ring-2 ring-violet-500" : ""
      }`}
      onClick={onToggle}
    >
      {product.image_url && (
        <img
          src={product.image_url}
          alt={product.name}
          className="w-full h-40 object-cover rounded-lg"
        />
      )}

      <div className="flex justify-between items-start gap-2">
        <div>
          <div className="text-xs text-neutral-600 dark:text-white/70">
            {product.brand} · {product.category}
          </div>
          <Link
            href={`/products/${product.id}`}
            onClick={(e) => e.stopPropagation()}
            className="font-semibold leading-snug hover:underline"
          >
            {product.name}
          </Link>
        </div>
        <input
          type="checkbox"
          checked={selected}
          onChange={onToggle}
          onClick={(e) => e.stopPropagation()}
          className="mt-1 shrink-0"
        />
      </div>

      <div className="flex items-baseline gap-2">
        <span className="font-semibold text-lg">৳{discounted.toLocaleString()}</span>
        {product.discount_pct > 0 && (
          <span className="text-xs line-through text-neutral-500 dark:text-white/50">
            ৳{product.price.toLocaleString()}
          </span>
        )}
      </div>

      <div className="flex justify-between text-xs text-neutral-600 dark:text-white/70">
        <span>{product.rating ? `★ ${product.rating}` : "No rating yet"}</span>
        <span>{product.stock > 0 ? `${product.stock} in stock` : "Out of stock"}</span>
      </div>
    </div>
  );
}
