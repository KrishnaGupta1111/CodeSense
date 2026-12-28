export type Product = { id: number; name: string; priceCents: number };
export type Review = { stars: number; text: string };

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { credentials: "include", ...options });
  if (!response.ok) throw new Error(`request failed: ${response.status}`);
  return response.json();
}

export async function getProduct(id: number): Promise<Product> {
  return request<Product>(`/products/${id}`);
}

export async function getProducts(page = 1): Promise<Product[]> {
  return request<Product[]>(`/products?page=${page}`);
}

export async function getReviews(productId: number): Promise<Review[]> {
  return request<Review[]>(`/products/${productId}/reviews`);
}
