// Quantity helpers: "250 g", "3 pcs", and "1 pc" for a single piece.

export function formatQty(quantity: number, unit: string): string {
  return `${quantity} ${unit === "pcs" && quantity === 1 ? "pc" : unit}`;
}
