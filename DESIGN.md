---
name: Mewgenics API
description: A reference drawn like the backpack of a scruffy cat, with real data in every pocket.
colors:
  ground: "#b9b89c"
  paper: "#e0dfdc"
  paper-side: "#d6d5d2"
  ribbon: "#ecebe8"
  ribbon-tail: "#a9a7a3"
  pocket: "#c9c7c3"
  pocket-hover: "#efede8"
  ink: "#151313"
  rule: "#15131355"
  white: "#ffffff"
  night: "#2b2929"
  night-text: "#efede8"
  yellow: "#efe19a"
  red: "#b4595c"
  green: "#4c7a54"
  green-hover: "#3d6545"
  lavender: "#9a9ccf"
  lavender-deep: "#6f72a8"
  focus: "#1f2260"
typography:
  title:
    fontFamily: "Mali, cursive"
    fontSize: "clamp(2.75rem, 1.6rem + 4.6vw, 4.625rem)"
    fontWeight: 700
    lineHeight: 1.05
  heading:
    fontFamily: "Mali, cursive"
    fontSize: "1.6875rem"
    fontWeight: 700
    lineHeight: 1.05
  group:
    fontFamily: "Mali, cursive"
    fontSize: "1.3125rem"
    fontWeight: 700
    lineHeight: 1.05
  body:
    fontFamily: "Andika, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.55
  small:
    fontFamily: "Andika, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.4
  code:
    fontFamily: "M PLUS 1 Code, monospace"
    fontSize: "0.875rem"
    fontWeight: 500
  code-small:
    fontFamily: "M PLUS 1 Code, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.6
rounded:
  paper: "2px"
  sheet: "6px"
  small: "5px"
spacing:
  "1": "0.25rem"
  "2": "0.5rem"
  "3": "0.75rem"
  "4": "1rem"
  "5": "1.5rem"
  "6": "2.25rem"
components:
  sheet-paper:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.paper}"
    padding: "{spacing.6}"
  sheet-side:
    backgroundColor: "{colors.paper-side}"
    textColor: "{colors.ink}"
    rounded: "{rounded.paper}"
  sheet-white:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sheet}"
  sheet-night:
    backgroundColor: "{colors.night}"
    textColor: "{colors.night-text}"
    typography: "{typography.code-small}"
    rounded: "{rounded.paper}"
  ribbon-title:
    backgroundColor: "{colors.ribbon}"
    textColor: "{colors.ink}"
    typography: "{typography.title}"
    padding: "0.95rem 2rem 1.35rem"
  ribbon-brand:
    backgroundColor: "{colors.ribbon}"
    textColor: "{colors.ink}"
    typography: "{typography.heading}"
    padding: "0.85rem 2.25rem 0.95rem"
  button-go:
    backgroundColor: "{colors.green}"
    textColor: "{colors.white}"
    typography: "{typography.group}"
    rounded: "{rounded.small}"
    padding: "0.75rem 4.25rem 0.9rem 1.5rem"
  button-go-hover:
    backgroundColor: "{colors.green-hover}"
  button-quiet:
    backgroundColor: "{colors.pocket}"
    textColor: "{colors.ink}"
    rounded: "{rounded.small}"
    padding: "0.2rem 0.75rem 0.3rem"
  button-quiet-hover:
    backgroundColor: "{colors.yellow}"
  pocket:
    backgroundColor: "{colors.pocket}"
    textColor: "{colors.ink}"
    rounded: "{rounded.paper}"
    height: "3.125rem"
  pocket-hover:
    backgroundColor: "{colors.pocket-hover}"
  pocket-picked:
    backgroundColor: "{colors.red}"
    textColor: "{colors.white}"
  index-current:
    backgroundColor: "{colors.yellow}"
    textColor: "{colors.ink}"
    rounded: "{rounded.small}"
  field:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.code}"
    rounded: "{rounded.small}"
    padding: "0.5rem 0.75rem"
  notice:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.small}"
    rounded: "{rounded.small}"
    padding: "{spacing.3} {spacing.4}"
  label:
    backgroundColor: "{colors.pocket}"
    textColor: "{colors.ink}"
    typography: "{typography.heading}"
    rounded: "{rounded.paper}"
    padding: "0.45rem 3.5rem 0.6rem 2rem"
  sitter:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.group}"
    rounded: "{rounded.sheet}"
    padding: "0.85rem 1.25rem 1.05rem"
---

# Design System: Mewgenics API

## Overview

**Creative North Star: "The Cat's Backpack"**

The site looks like the inventory of a scruffy cat: worn grey paper, thick uneven ink, ribbons with the names of things, and pockets you can open. It borrows the mood of the game without copying its art, because permission to use that art is not confirmed. Every drawing in the repository was made for this project.

The look serves a reference for experienced developers. The hand-drawn part is the container: edges, ribbons, headings and the cat. What developers read and copy, such as parameters, requests and responses, stays straight, still and high in contrast.

**Key Characteristics:**

- Warm grey paper in several tones, with a thin line around paper and a thick one around what speaks or is pressed.
- Small-cap hand lettering for names, a plain text face for reading, a code face for data.
- Three working colours, each with a single meaning: yellow, red and green.
- Real records and counts, never sample shapes.
- One character, the cat, which reacts to the request and comments on the pages that have none.

## Colors

Worn paper greys with black ink, and muted colours that always mean something.

### Primary

- **Pocket Red** (`red`): the picked option. Also the text caret and the mark of an error notice.

### Secondary

- **Go Green** (`green`, `green-hover`): the one button that runs something on the page.

### Tertiary

- **Tab Yellow** (`yellow`): where you are in the index, hover on quiet buttons, selected text, and focus on dark sheets.
- **Cat Lavender** (`lavender`, `lavender-deep`): drawings only.
- **Focus Blue** (`focus`): the keyboard focus ring on light surfaces, and nothing else.

### Neutral

- **Worn Ground** (`ground`): the page, with scribbled doodles. The darkest thing on it is their line, `#a5a386`.
- **Sheet Greys** (`paper`, `paper-side`): the main sheet and the index, with worn patches.
- **Ribbon Greys** (`ribbon`, `ribbon-tail`): the front of a ribbon and its folded tails.
- **Pocket Greys** (`pocket`, `pocket-hover`): things to press.
- **Ink** (`ink`, `rule`): text and lines; `rule` is ink at a third of its strength, for table rows.
- **White**: what the reader takes away or fills in: the request, the key field and notices.
- **Night** (`night`, `night-text`): what the API answered.

### Named Rules

**The One Meaning Rule.** Yellow is where you are, red is what you picked, green runs. Do not use them to decorate or to group.

**The Never Colour Alone Rule.** Each state also changes something else: a thicker line, larger type, bold text or words.

## Typography

**Display Font:** Mali 700 (with cursive)
**Body Font:** Andika 400 and 700 (with sans-serif)
**Label/Mono Font:** M PLUS 1 Code 500 (with monospace)

Mali in small caps gives names a hand-lettered voice. Andika keeps similar letters apart and has some of the same handwriting in it. M PLUS 1 Code is narrow, so requests fit beside the page.

### Hierarchy

- **Title** (`title`): the page name, once, inside a ribbon.
- **Heading** (`heading`): sections of a sheet and the brand.
- **Group** (`group`): groups of the index, and the label of the green button.
- **Body** (`body`): reading text, at most `--measure` wide (58ch, about 65 characters).
- **Small** (`small`): hints, notices and the footer.
- **Code** (`code`, `code-small`): parameters, values, counts, requests and responses.

### Named Rules

**The Name Rule.** Mali is for names, buttons, pocket numbers and what the cat says. Every other sentence is set in Andika.

**The Exact Text Rule.** Anything that goes in a request appears in M PLUS 1 Code, spelled and cased as the API expects it.

## Layout

The page is at most 90rem wide. From 75rem the pages of a resource and the home have three columns: the index (16.375rem), the main sheet (up to 40.625rem) and the request panel (20 to 24.5rem), which stays in view while the filters scroll. The response gives up its height so that the panel fits in the window. Under 48rem of height the cat is smaller, and under 43rem the panel scrolls with the page. From 60rem to 75rem the panel moves into the main column, between the pockets and the filters. Between 75rem and 80rem the title is smaller, and up to 87.5rem the slot names go under their drawings, because the main sheet is at its narrowest. Pages that only explain, and the account, use a single column of up to 48rem, and from 88rem the cat sits beside it. Below 60rem the index folds behind a "Contents" button. Below 40rem tables lose their columns and the slot names go under their drawings. Nothing scrolls sideways at 320px.

Sheets are separated by 2.25rem. Inside them, padding is 2.25rem, or 1.5rem by 1rem on narrow screens. Related lines sit 0.5 to 0.75rem apart, and there is more space above a heading than below it.

## Elevation & Depth

There are no shadows. Depth comes from overlap and ink: a ribbon covers the top edge of its sheet, the current tab sticks out of the index, and the cat hangs over the request.

### Named Rules

**The Paper Rule.** Things lie on top of each other or they do not. No shadow, blur or glow suggests height.

## Shapes

The ink line is a nine-slice SVG used as `border-image`. Its weight says what the thing does, not how big it is. The thin pens, `paper` and `pocket`, draw paper and the pockets on it. The thick ones, `sheet` and `small`, draw what speaks or is pressed: the request, the cat's words, notices, buttons and fields. The line sits over the edge of the background, so any background colour works. Classes get it with `composes` from `web/src/styles/ink.module.css`. Corners are nearly square (2px, 5px and 6px); the wobble does the work.

A picked or invalid control has a thicker line (19px wide, 9px outside).

Drawings have black outlines with round joins and flat fills from the palette. They live as paths in `web/src/drawings/`.

The icons of GitHub, Discord and Docker are our own drawings in one flat colour, the one of the text beside them. They go only before the name of the service, in a link or a button, and never replace it.

### Named Rules

**The One Pen Rule.** Every edge comes from `ink.module.css` or a drawing with the same uneven line. Table rows are the only straight lines. Only with forced colours do edges become plain borders, because the ink is an image.

## Components

Each component is an `.astro` file with its own CSS Module in `web/src/components/`. Shared values live in `web/src/styles/tokens.css`.

### Sheet

A piece of paper with an inked edge. The tone says what is on it: `paper` for content, `side` for the index, `white` for the request, `night` for a response.

### Ribbon

A folded ribbon with a name on it. `title` holds the only `h1` of the page and overlaps its sheet; `brand` holds the name of the site. The line is 3.5px, and 3px on narrow screens, where the tails are shorter too.

### Button

- **Go:** a green sign that points at the response, with white Mali text; darker on hover. One per page.
- **Quiet:** pocket grey, smaller; yellow on hover. For everything else: copying, opening, signing in, revoking. With an address it is a link.
- **Hover:** only with a mouse. A touch screen would keep it after the tap.
- **Pressed:** moves down 2px.
- **Busy:** pocket grey with ink text, the same width, and a label that says what is happening ("Running"). It is `aria-disabled`, not `disabled`, so it keeps the focus.
- **Copy:** says "Copied" for two seconds. If the browser refuses, it selects the text and says so.
- **Focus:** a 3px `focus` ring, 5px away from the edge; `yellow` on night sheets.

### Sound button

A quiet button beside the GitHub link, always in view, with our own speaker and the word MEOW. Every "Copy" button of the site meows once when pressed, unless this button is off. Off, the waves of the speaker become a cross. Turning it on meows, as a sample. The browser remembers the choice. The meow is made in `web/src/scripts/sound.ts`, not taken from the game. Below 37rem the button and "Contents" go on a line under the brand.

### Pocket grid

The signature component. A table of radio buttons where each pocket shows how many records match its row and column. Picking one turns it red, thickens its line, enlarges its number, and rewrites the request and the response. The arrow keys move between pockets. A pocket moves down 2px when pressed, like a button.

On the home each pocket also has a drawing of what is inside. Those are 6.75rem high, or 3.75rem on narrow screens, with the drawing beside the number.

Resources that divide in one way only use a list of labelled pockets, with the same behaviour.

### Request panel

A white sheet with the request and a quiet "Copy" button, the key field, the green button and a night sheet with the response. The heading identifies an example or a live response, with its status, the matches of a list and the requests left. Examples are available without a key. A request without an example shows a short status message. Below 75rem the response body has a fixed height when present.

The key is masked, with a quiet "Show key" button, and stays in the tab until it closes. The hosted site asks for a key before running a live request. The link to get a key carries the reference page and filters so the visitor can return after creating one. The address of the page keeps the request, so it survives a reload and can be shared. The first request of a page leaves the address clean.

### Item card

A paper sheet on the night one, with the first item of the response: its name, slot, rarity, description, damage, uses, effects and sets, and a link to the wiki. What the wiki does not say is left out. Examples of items open as a card and live responses always open as JSON. A quiet button, "Show JSON" or "Show card", switches between them, and the examples keep the choice until the page is left.

### Request bar

A white sheet fixed to the bottom of the window after scrolling past the request panel. It shows the request in one line, "Copy" and a link to the panel. Below 40rem it shows just the link. The page scrolls focused controls clear of it. It leaves when the window is under 24rem high, as with a high zoom.

### Field

A bold label above, a white input with code text, and a hint below. An invalid field gets the thicker line and a notice that says how to fix it.

### Notice

White, with a red warning triangle and a sentence that names the problem and the next step. It appears next to what failed, and describes the field when the field is the problem.

### Index

Entries with their record counts aligned on the right. The current page is a bold yellow tab that sticks out of the sheet.

### Filter form

One row per filter, separated by `rule` lines: the parameter, its meaning and a control with the real values. Changing one rewrites the request, and picking a pocket fills in the form. On narrow screens each filter becomes a small block. A filter has a meaning only when its name and values do not say it.

An invalid value blocks copying and running the request. When the field is left it gets the thicker line and a bold sentence explaining how to correct it. Presets replace the current filters and offer one undo.

### Fields

One row per field of a record: its name, its type and its meaning. Each object inside the record has its own table under its name, and the types link to it. The text comes from the models of the API, never from the website.

### Page

The title ribbon over its paper sheet. The sheet leaves 6rem at the top, so the tails of the ribbon never cover text.

### Account loading

Three empty pockets, one for each key that an account can have, and the cat looking out of them in turn while the API answers. It holds the edge with its paws, looks to one side and then to the other, eyes before head, and ducks to change pocket: 1.6s in each one. The sheet starts as high as the sign-in view on a wide screen and grows down with the answer. The sitting cat and the footer wait hidden, for 5 seconds at most, so that they appear in their final place instead of moving. With reduced motion the cat stays in the middle pocket.

### Label

A slip of `pocket` paper, slightly turned and held with tape, over the top edge of a sheet. It holds the `h2` of the sheets that follow the first one on a page.

### Snippet

A white sheet with a request and its "Copy" button, or a night sheet with a response. For code inside a page.

### Question

A white `dialog` over a `rule` backdrop, before anything that cannot be undone. It names what will stop working. The action comes first, in a quiet button that repeats the verb, and "Cancel" has the focus.

### Cat

It hangs over the request and ducks while one runs. It hides in 0.2s and comes back in 0.5s, with `--ease-out`, and stays down for at least 0.4s so that a fast answer still shows the gesture. The answer never waits for it.

It wears the slot of the first item in the response: glasses, a hat, beads, a ring on the tail, a sword in its teeth, or a fish bone. For a record of any other resource it wears the resource: a mortarboard for classes, a wand in its paw for abilities, a backpack on its head for item sets, an eyepatch for enemies, a third eye for mutations, a bandage for disorders and a thermometer for status effects. One drawing per slot or resource, not per record, in `web/src/drawings/worn.ts`. It ducks to change. A white bubble beside it has one short joke about what it wears, an empty list, a key that was not accepted, a limit or a lost connection; the panel says what happened in plain words. The bubble is hidden from screen readers. The cat and what it wears are 0.6 of their size in low windows beside the grid, and 0.75 below 26rem of width.

On the pages without a request (`Sitter`) it sits still and says one short sentence in a white bubble. The sentence is a joke about the page, never the only place where something is explained.

The drawing is decoration for screen readers and stays still with reduced motion.

## Do's and Don'ts

### Do:

- **Do** take counts, values and example responses from the built database.
- **Do** keep "Unofficial fan project" visible on every page, and the wiki attribution in the footer.
- **Do** check text over `ground` against the line of its doodles (`#a5a386`), and use `ink` for it.
- **Do** keep requests and responses upright, still and selectable.
- **Do** add a new colour, size or space to `tokens.css` before using it in more than one component.

### Don't:

- **Don't** use art, logos or typefaces from the game until permission is confirmed.
- **Don't** add shadows, gradients, blur or rounded pills.
- **Don't** draw an edge with a plain CSS border.
- **Don't** put small text in white on `red` or `green` below body size; those pairs barely pass 4.5:1.
- **Don't** animate anything other than the cat. Buttons and pockets move down 2px when pressed, without a transition.
- **Don't** show a second green button on a page.
