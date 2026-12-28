import { getProduct } from "./api";
import { escapeHtml, formatPrice } from "./format";

export async function showProduct(id: number, element: HTMLElement) {
  const product = await getProduct(id);
  element.innerHTML = `<h1>${escapeHtml(product.name)}</h1><p>${formatPrice(product.priceCents)}</p>`;
}

export function showError(message: string, element: HTMLElement) {
  element.textContent = message;
}
