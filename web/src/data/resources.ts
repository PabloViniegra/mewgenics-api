import { countOf, firstMatch, one, valuesOf } from "./catalog";

export interface Filter {
  name: string;
  /** Only when the name and the values do not say it already. */
  meaning?: string;
  control:
    | { kind: "text" | "flag" }
    | { kind: "choices" | "ids" | "sort"; values: string[] }
    | { kind: "number"; min: number; max: number };
}

export interface Pocket {
  label: string;
  total: number;
  /** Path and parameters of its request. */
  target: string;
}

export interface Pockets {
  title: string;
  intro: string;
  /** What the numbers count. */
  unit: string;
  /** Names of the columns of a table. Without them, each row is one pocket of a list. */
  columns?: { corner: string; names: string[] };
  rows: { label: string; pockets: Pocket[] }[];
}

export interface ResourcePage {
  slug: string;
  title: string;
  intro: string;
  notes: string[];
  filters: Filter[];
  pockets: Pockets;
  /** Target of the pocket that starts open. */
  picked: string;
  /** Response of each target. */
  examples: Record<string, unknown>;
  recordPath: string;
}

interface Definition extends Omit<ResourcePage, "pockets" | "examples" | "picked" | "recordPath"> {
  /** Name of the resource in the database. */
  resource: string;
  picked: Record<string, string>;
  pockets: Omit<Pockets, "rows" | "columns"> & {
    row: { filter: string; values: string[] };
    column?: { filter: string; values: string[] };
  };
}

function choices(resource: string, name: string, meaning?: string): Filter {
  const control = { kind: "choices" as const, values: valuesOf(resource, name) };
  return meaning ? { name, meaning, control } : { name, control };
}

function ids(resource: string, name: string, meaning: string): Filter {
  return { name, meaning, control: { kind: "ids", values: valuesOf(resource, name) } };
}

function flag(name: string, records: string): Filter {
  const meaning = `${records}: true asks for only these, and false leaves them out.`;
  return { name, meaning, control: { kind: "flag" } };
}

function bound(name: string, meaning: string): Filter {
  return { name, meaning, control: { kind: "number", min: 0, max: 1_000_000 } };
}

function withCommon(own: Filter[], sorts: string[] = []): Filter[] {
  const values = ["name", ...sorts].flatMap((sort) => [sort, `-${sort}`]);
  return [
    { name: "q", meaning: "Text in the name, ignoring case and accents.", control: { kind: "text" } },
    ...own,
    { name: "sort", meaning: "Order. A minus sign reverses it.", control: { kind: "sort", values } },
    {
      name: "limit",
      meaning: "Records per page, from 1 to 100. Default: 50.",
      control: { kind: "number", min: 1, max: 100 },
    },
    {
      name: "offset",
      meaning: "Records to skip. Default: 0.",
      control: { kind: "number", min: 0, max: 100_000 },
    },
  ];
}

/** Turn a definition into pockets with their totals and example responses. */
function page({ resource, pockets, picked, ...rest }: Definition): ResourcePage {
  const { row, column, ...texts } = pockets;
  const examples: Record<string, unknown> = {};
  const first = firstMatch(resource, picked).data[0] ?? firstMatch(resource, {}).data[0];
  if (!first) throw new Error(`The database has no records for ${resource}.`);

  // The parameters follow the order of the filters, as they do when the form writes them.
  function targetOf(values: Record<string, string>): string {
    const query = rest.filters
      .filter(({ name }) => values[name])
      .map(({ name }) => `${name}=${values[name]}`);
    return `/v1/${rest.slug}?${[...query, "limit=1"].join("&")}`;
  }

  function pocket(values: Record<string, string>): Pocket {
    const target = targetOf(values);
    const example = firstMatch(resource, values);
    examples[target] = example;
    return { label: Object.values(values).join(", "), total: example.pagination.total, target };
  }

  return {
    ...rest,
    pockets: {
      ...texts,
      ...(column && {
        columns: { corner: `${row.filter} × ${column.filter}`, names: column.values },
      }),
      rows: row.values.map((value) => ({
        label: value,
        pockets: column
          ? column.values.map((other) => pocket({ [row.filter]: value, [column.filter]: other }))
          : [pocket({ [row.filter]: value })],
      })),
    },
    picked: targetOf(picked),
    examples,
    recordPath: `/v1/${rest.slug}/${encodeURIComponent(first.id)}`,
  };
}

const EFFECT_ID = "Status effect id, such as poison.";
const CLASSES = valuesOf("abilities", "class");

// Classes have no filters of their own, so their pockets ask for one record.
const classes: ResourcePage = {
  slug: "classes",
  title: "Classes",
  intro:
    "The classes a cat can have, with the stats each one raises and lowers and the stats it can gain on level up.",
  notes: ["To get the abilities of a class, use the class filter of abilities."],
  filters: withCommon([]),
  pockets: {
    title: "Pick a class",
    intro: "Each pocket holds the number of abilities of a class. Open one to ask for that class by id.",
    unit: "abilities",
    rows: CLASSES.map((id) => ({
      label: id,
      pockets: [
        {
          label: id,
          total: firstMatch("abilities", { class: id }).pagination.total,
          target: `/v1/classes/${id}`,
        },
      ],
    })),
  },
  picked: "/v1/classes/mage",
  recordPath: "/v1/classes/mage",
  examples: {
    "/v1/classes?limit=1": firstMatch("classes", {}),
    ...Object.fromEntries(CLASSES.map((id) => [`/v1/classes/${id}`, one("classes", id)])),
  },
};

export const resourcePages: ResourcePage[] = [
  page({
    slug: "abilities",
    title: "Abilities",
    resource: "abilities",
    intro:
      "Active and passive abilities of every class, base and upgraded, with their mana cost, power and status effects.",
    notes: [
      "The type, power, element and mana cost filters look at the base version only. The status effect filter also covers the upgraded one.",
      "A mana cost given as a range matches when any part of it is within the bounds.",
    ],
    filters: withCommon(
      [
        choices("abilities", "kind"),
        choices("abilities", "class", "Class it belongs to."),
        choices("abilities", "type", "What it does. Only active abilities have one."),
        choices("abilities", "power_type", "What its power does."),
        choices("abilities", "element"),
        choices("abilities", "tag", "Tag that the wiki gives it."),
        ids("abilities", "status_effect", EFFECT_ID),
        bound("mana_cost_min", "Lowest mana cost."),
        bound("mana_cost_max", "Highest mana cost."),
        flag("basic_attack", "Basic attacks"),
        flag("unused", "Abilities in the files that the game does not use"),
      ],
      ["mana_cost"],
    ),
    pockets: {
      title: "Pick a pocket",
      intro: "Each pocket holds the number of abilities for two filters. Open one to write its request.",
      unit: "abilities",
      row: { filter: "class", values: CLASSES },
      column: { filter: "kind", values: ["active", "passive"] },
    },
    picked: { class: "mage", kind: "active" },
  }),
  page({
    slug: "items",
    title: "Items",
    resource: "items",
    intro:
      "Everything a cat can wear, wield or swallow. Filter by slot, rarity, element or set, and get each item with its status effects linked by id.",
    notes: [],
    filters: withCommon([
      choices("items", "rarity"),
      choices("items", "slot", "Where it goes."),
      choices("items", "element"),
      ids("items", "set", "Item set id, such as barbed."),
      ids("items", "status_effect", "Status effect id, such as thorns."),
      flag("cursed", "Cursed items"),
      flag("parasite", "Parasites"),
      flag("quest", "Quest items"),
      flag("side_quest", "Side quest items"),
      flag("unused", "Items in the files that the game does not use"),
    ]),
    pockets: {
      title: "Pick a pocket",
      intro: "Each pocket holds the number of items for two filters. Open one to write its request.",
      unit: "items",
      row: { filter: "slot", values: ["face", "head", "neck", "trinket", "weapon", "consumable"] },
      column: { filter: "rarity", values: ["common", "uncommon", "rare", "very-rare"] },
    },
    picked: { slot: "neck", rarity: "common" },
  }),
  page({
    slug: "item-sets",
    title: "Item sets",
    resource: "item_sets",
    intro:
      "Items that give a bonus when a cat wears enough of them. Each set comes with its bonus, the pieces it needs and its items.",
    notes: [],
    filters: withCommon([
      ids("item_sets", "item", "Id of an item of the set."),
      ids("item_sets", "status_effect", EFFECT_ID),
    ]),
    pockets: {
      title: "Pick a status effect",
      intro:
        "Each pocket holds the number of sets whose bonus refers to a status effect. Only effects with more than one set are here.",
      unit: "item sets",
      row: {
        filter: "status_effect",
        values: valuesOf("item_sets", "status_effect").filter(
          (id) => firstMatch("item_sets", { status_effect: id }).pagination.total > 1,
        ),
      },
    },
    picked: { status_effect: "shield" },
  }),
  classes,
  page({
    slug: "enemies",
    title: "Enemies",
    resource: "enemies",
    intro:
      "Enemies, minibosses and bosses, with their stats, the places where they appear and their champion version.",
    notes: [
      "The location filter also returns the enemies found everywhere, whose location id is all.",
      "Health given as a range matches when any part of it is within the bounds.",
    ],
    filters: withCommon(
      [
        choices("enemies", "type"),
        choices("enemies", "location", "Place where it appears."),
        bound("health_min", "Lowest health."),
        bound("health_max", "Highest health."),
        flag("champion", "Enemies with a champion version"),
      ],
      ["health"],
    ),
    pockets: {
      title: "Pick a place",
      intro: "Each pocket holds the number of enemies in a location. Open one to write its request.",
      unit: "enemies",
      row: {
        filter: "location",
        values: valuesOf("enemies", "location").filter((id) => id !== "all"),
      },
    },
    picked: { location: "the-sewers" },
  }),
  page({
    slug: "mutations",
    title: "Mutations",
    resource: "mutations",
    intro:
      "Mutations and birth defects by body part, with the stats they raise and lower and the status effects they refer to.",
    notes: [],
    filters: withCommon([
      choices("mutations", "kind"),
      choices("mutations", "body_part"),
      choices("mutations", "tag", "Tag that the wiki gives it."),
      choices("mutations", "stat_up", "Stat it raises."),
      choices("mutations", "stat_down", "Stat it lowers."),
      ids("mutations", "status_effect", EFFECT_ID),
    ]),
    pockets: {
      title: "Pick a pocket",
      intro: "Each pocket holds the number of mutations for two filters. Open one to write its request.",
      unit: "mutations",
      row: { filter: "body_part", values: valuesOf("mutations", "body_part") },
      column: { filter: "kind", values: ["mutation", "birth-defect"] },
    },
    picked: { body_part: "tail", kind: "mutation" },
  }),
  page({
    slug: "disorders",
    title: "Disorders",
    resource: "disorders",
    intro: "Disorders a cat can have, with what each one does and the pools it comes from.",
    notes: ["A disorder can be in several pools, so the pockets add up to more than the total."],
    filters: withCommon([
      choices("disorders", "pool", "Pool it comes from."),
      ids("disorders", "status_effect", EFFECT_ID),
    ]),
    pockets: {
      title: "Pick a pool",
      intro: "Each pocket holds the number of disorders in a pool. Open one to write its request.",
      unit: "disorders",
      row: { filter: "pool", values: valuesOf("disorders", "pool") },
    },
    picked: { pool: "mental" },
  }),
  page({
    slug: "status-effects",
    title: "Status effects",
    resource: "status_effects",
    intro:
      "Buffs, debuffs and the other effects that abilities, items, sets, mutations and disorders refer to by id.",
    notes: ["The type is null when the wiki does not give one."],
    filters: withCommon([
      choices("status_effects", "type"),
      ids("status_effects", "status_effect", "Id of another status effect that it refers to."),
      flag("unused", "Effects in the files that the game does not use"),
    ]),
    pockets: {
      title: "Pick a type",
      intro: "Each pocket holds the number of status effects of a type. Open one to write its request.",
      unit: "status effects",
      row: { filter: "type", values: valuesOf("status_effects", "type") },
    },
    picked: { type: "debuff" },
  }),
];

/** Pockets of the first page, one for each resource. */
export const start: Pick<ResourcePage, "pockets" | "picked" | "examples"> = {
  pockets: {
    title: "Pick a resource",
    intro: "Each pocket holds the number of records of a resource. Open one to write a request for its first record.",
    unit: "records",
    rows: resourcePages.map(({ slug }) => ({
      label: slug,
      pockets: [
        { label: slug, total: countOf(slug.replace("-", "_")), target: `/v1/${slug}?limit=1` },
      ],
    })),
  },
  picked: "/v1/items?limit=1",
  examples: Object.fromEntries(
    resourcePages.map(({ slug }) => [
      `/v1/${slug}?limit=1`,
      firstMatch(slug.replace("-", "_"), {}),
    ]),
  ),
};
