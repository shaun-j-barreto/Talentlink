/**
 * Parse a comma or newline separated list of values.
 *
 * Empty items are dropped so a trailing separator never creates a blank
 * keyword. Whitespace inside an item is preserved after trimming the edges.
 */
export function parseList(value: string): string[] {
  return value
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean)
}
