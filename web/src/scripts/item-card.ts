interface Named {
  name: string;
}

interface Quantity {
  text: string;
}

interface Item extends Named {
  slot: string | null;
  rarity: string | null;
  description: string | null;
  wiki_url: string;
  uses: Quantity | null;
  damage: Quantity | null;
  sets: Named[];
  status_effects: (Named & { quantity: Quantity | null })[];
}

export interface Card {
  name: string;
  slot: string | null;
  /** Slot and rarity, as the filters write them. */
  kind: string;
  description: string;
  facts: string[];
  wikiUrl: string;
}

/** The first item of a response as a card, or nothing when the response has no item. */
export function itemCard(target: string, body: unknown): Card | undefined {
  if (!/^\/v1\/items(?=[/?]|$)/.test(target)) return undefined;
  const { data } = (body ?? {}) as { data?: Item[] };
  const item = data ? data[0] : (body as Item | undefined);
  // An error, of the API or of a proxy before it, is JSON too.
  if (!item?.status_effects) return undefined;
  const { name, slot, rarity, description, uses, damage, sets, status_effects } = item;
  return {
    name,
    slot,
    kind: [slot, rarity].filter(Boolean).join(" · "),
    description: description ?? "",
    facts: [
      ...(damage ? [`Damage: ${damage.text}`] : []),
      ...(uses ? [`Uses: ${uses.text}`] : []),
      ...status_effects.map((effect) => [effect.name, effect.quantity?.text].filter(Boolean).join(" ")),
      ...sets.map((set) => `Set: ${set.name}`),
    ],
    wikiUrl: item.wiki_url,
  };
}
