# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Astro with CSS Modules, chosen by the owner. Firebase Hosting will serve the site and forward `/v1`
and `/auth` to the API on Cloud Run.

## Users

- **Primary:** experienced developers in the Mewgenics community who build bots, websites and tools.
  They come with a task, know what a REST API is, and want the reference: paths, filters, limits and
  errors.
- **Also:** people who run their own copy with Docker, without accounts or keys.
- **Secondary:** people reading the project as part of its author's portfolio.

## Product Purpose

A free, read-only HTTP API with structured Mewgenics game data taken from the Mewgenics Wiki. The site
documents it, lets a developer try it, and lets them sign in to create and revoke API keys. It works
when the community uses the data in its own bots and websites, and anyone can run a copy with one
command.

## Positioning

The wiki is written for reading; this API gives the same facts as linked, typed and filterable
records. It never queries the wiki while serving a request, and the whole thing, data included, can be
run by anyone.

## Operating Context

- Developers read the reference next to an editor and a terminal, copy a request, and come back to
  check a filter or an error.
- The account page is a short, occasional visit: sign in, create a key, copy it once, leave.

## Capabilities and Constraints

- Resources: abilities, items, item sets, classes, enemies and bosses, mutations, disorders and status
  effects. All of them have pagination and filters.
- The documentation includes a request builder of our own: it offers the real filters of each
  resource, writes the request to copy, and runs it with the key of the visitor.
- Sign-in only with GitHub or Discord. Three keys per account; a key is shown once.
- Each key allows 60 requests per minute and 5,000 per UTC day.
- The official instance requires a key. The documentation is open to everyone and shows example
  responses without signing in.
- Sign-in returns to `/account`, with `?error=sign_in_failed` when it fails.
- `/changes` lists what the latest weekly refreshes added, changed or removed; `/v1/changes` has the
  whole log.
- Unknown data is `null`; the site never fills it in.
- Site language: English only.
- Out of scope for v1: events, chapters, weather, tiles, achievements, music, familiars, translations,
  GraphQL and paid plans.

## Brand Commitments

- Name: Mewgenics API. An unofficial fan project, not affiliated with the developers of the game.
  Nobody should be able to mistake the site for an official one.
- It must not look like a generic documentation template.
- The owner wants to use game art, logos or typefaces with attribution. **Open:** no fan content policy
  has been found, so the permission of the rights holders is not confirmed. The design must work
  without that material until it is.
- Game data keeps the attribution of the Mewgenics Wiki and its CC BY-SA 4.0 licence.

## Evidence on Hand

- 3,411 real records in `data/mewgenics.sqlite`, built from the snapshot in `data/raw/`.
- The OpenAPI document of the running API, at `/openapi.json`.
- There are no users, usage figures or testimonials yet. Do not invent them.

## Product Principles

1. The reference comes first: a path, a filter or a limit must be quick to find and safe to copy.
2. Show real records and real responses, not descriptions of them.
3. Say what is limited, missing or unofficial in plain words.
4. A copy run by someone else is a first-class use, not a footnote.

## Accessibility & Inclusion

No standard set by the owner. Working assumption: WCAG 2.2 level AA.
