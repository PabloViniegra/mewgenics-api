import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { describe, type Schema } from "./fields";

const path = resolve("../data/mewgenics.sqlite");
if (!existsSync(path)) {
  throw new Error(`${path} is missing. Run "uv run mewgenics-ingest build" first.`);
}
const database = new DatabaseSync(path, { readOnly: true });

export function countOf(resource: string): number {
  const row = database
    .prepare("SELECT count(*) AS total FROM records WHERE resource = ?")
    .get(resource);
  const total = Number(row?.["total"]);
  if (!total) throw new Error(`The database has no ${resource}.`);
  return total;
}

export function valuesOf(resource: string, facet: string): string[] {
  return database
    .prepare("SELECT DISTINCT value FROM facets WHERE resource = ? AND key = ? ORDER BY value")
    .all(resource, facet)
    .map((row) => String(row["value"]));
}

function metadata(key: string): string {
  const row = database.prepare("SELECT value FROM metadata WHERE key = ?").get(key);
  if (!row) throw new Error(`The database has no ${key}. Run "uv run mewgenics-ingest build" again.`);
  return String(row["value"]);
}

/** Day the wiki was read, such as `2026-12-28`. */
export function dataDate(): string {
  return metadata("downloaded_at").slice(0, 10);
}

export interface ChangedRecord {
  resource: string;
  id: string;
  name: string;
  /** Only in the records that changed. */
  fields?: string[];
}

export interface DataChanges {
  downloaded_at: string;
  added: ChangedRecord[];
  changed: ChangedRecord[];
  removed: ChangedRecord[];
}

/** What the API answers to `/v1/changes`, without its pagination. */
export function latestChanges(limit: number): DataChanges[] {
  return database
    .prepare("SELECT document FROM changes ORDER BY downloaded_at DESC LIMIT ?")
    .all(limit)
    .map((row) => JSON.parse(String(row["document"])));
}

/** Fields of the records of a resource, as the models of the API describe them. */
export function fieldsOf(resource: string) {
  const schemas: Record<string, Schema> = JSON.parse(metadata("json_schemas"));
  const schema = schemas[resource];
  if (!schema) throw new Error(`The database does not describe ${resource}.`);
  return describe(schema);
}

export interface Page {
  data: { id: string }[];
  pagination: { total: number; limit: number; offset: number };
}

/** What the API answers to `/{resource}/{id}`. */
export function one(resource: string, id: string): unknown {
  const row = database
    .prepare("SELECT document FROM records WHERE resource = ? AND id = ?")
    .get(resource, id);
  if (!row) throw new Error(`The database has no ${id} in ${resource}.`);
  return JSON.parse(String(row["document"]));
}

/** What the API answers to `?{facet}={value}&…&limit=1`. */
export function firstMatch(resource: string, filters: Record<string, string>): Page {
  const pairs = Object.entries(filters);
  // As in the API, a location also matches the enemies found everywhere.
  const where = pairs.map(
    ([key]) =>
      `AND id IN (SELECT id FROM facets WHERE resource = ? AND key = ?
        AND value IN (?${key === "location" ? ", 'all'" : ""}))`,
  );
  const documents = database
    .prepare(
      `SELECT document FROM records WHERE resource = ? ${where.join(" ")}
       ORDER BY name COLLATE NOCASE, id`,
    )
    .all(resource, ...pairs.flatMap(([key, value]) => [resource, key, value]));
  return {
    data: documents.slice(0, 1).map((row) => JSON.parse(String(row["document"]))),
    pagination: { total: documents.length, limit: 1, offset: 0 },
  };
}
