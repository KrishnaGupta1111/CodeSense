import { expect, test } from "vitest";

import { escapeHtml, formatPrice } from "../web/format";

test("formatPrice shows dollars", () => {
  expect(formatPrice(1250)).toBe("$12.50");
});

test("escapeHtml makes tags harmless", () => {
  expect(escapeHtml("<b>")).toBe("&lt;b&gt;");
});
