/** Decode common HTML entities in catalog labels (e.g. Additional Costs line items). */
export function decodeDisplayText(raw: string): string {
  return raw
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

/**
 * Presentation label for stored catalog strings. Decode entities only — do not pass through esc()
 * (esc would re-encode "&" to "&amp;" in the rendered text node).
 */
export function displayCatalogItemName(raw: string): string {
  return decodeDisplayText(raw);
}