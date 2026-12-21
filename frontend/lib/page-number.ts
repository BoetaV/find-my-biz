/** A page number from the address, which can hold anything. */
export const pageNumber = (value: unknown) =>
  Math.max(1, Math.min(1000, Math.trunc(Number(value)) || 1));
