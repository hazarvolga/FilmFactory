/** Mekân kimlikleri: continuity.json içinde `locations` bir sözlüktür (anahtar = kimlik). Bozuk metinde boş liste döner. */
export function locationIds(continuityText: string): string[] {
  try {
    const parsed = JSON.parse(continuityText) as { locations?: unknown };
    const loc = parsed?.locations;
    if (Array.isArray(loc)) {
      return loc.map((e) => (typeof e === 'string' ? e : String((e as { id?: unknown })?.id ?? ''))).filter(Boolean);
    }
    return loc && typeof loc === 'object' ? Object.keys(loc as Record<string, unknown>) : [];
  } catch {
    return [];
  }
}
