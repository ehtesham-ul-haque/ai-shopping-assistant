import ProductDetailClient from "@/components/ProductDetailClient";

// Next.js 16: route params are always async, even for pages that immediately
// hand off to a client component (see AGENTS.md / the version-16 upgrade guide).
export default async function ProductDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ProductDetailClient id={Number(id)} />;
}
