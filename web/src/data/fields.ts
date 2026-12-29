/** The parts of JSON Schema that the models of the API use. */
export interface Schema {
  description?: string;
  type?: string;
  $ref?: string;
  enum?: string[];
  anyOf?: Schema[];
  items?: Schema;
  properties?: Record<string, Schema>;
  $defs?: Record<string, Schema>;
}

export interface Field {
  name: string;
  /** Such as `string`, `Quantity` or `"active" | "passive"`. */
  type: string;
  list: boolean;
  nullable: boolean;
  /** Whether `type` is one of the objects inside the record. */
  object: boolean;
  meaning: string;
}

function field(name: string, schema: Schema): Field {
  const options = schema.anyOf ?? [schema];
  const [value, ...others] = options.filter(({ type }) => type !== "null");
  const list = value?.type === "array";
  const base = list ? value.items : value;
  const type =
    base?.$ref?.split("/").at(-1) ??
    base?.enum?.map((option) => JSON.stringify(option)).join(" | ") ??
    base?.type;
  if (!type || others.length || !schema.description) {
    throw new Error(`The website cannot describe the field ${name}: ${JSON.stringify(schema)}`);
  }
  return {
    name,
    type,
    list,
    nullable: options.length > 1,
    object: base?.$ref !== undefined,
    meaning: schema.description,
  };
}

function fields({ properties = {} }: Schema): Field[] {
  return Object.entries(properties).map(([name, schema]) => field(name, schema));
}

/** Fields of a record, and of the objects inside it. */
export function describe(schema: Schema) {
  return {
    record: fields(schema),
    objects: Object.entries(schema.$defs ?? {}).map(([name, value]) => ({
      name,
      fields: fields(value),
    })),
  };
}
