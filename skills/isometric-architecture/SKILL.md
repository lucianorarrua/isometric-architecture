---
name: isometric-architecture
description: Draws a Cloudcraft-style isometric architecture diagram as one self-contained interactive HTML file (plus a PNG for slides), with official AWS icons (or generic and custom ones for any other platform), network zones, guided flows and per-piece detail. Use when the user asks for an isometric, 3D or visual diagram of a cloud or system architecture, a diagram to present in a meeting, or to change one made with this skill ("draw the AWS diagram of this project", "something like Cloudcraft", "add a WAF to the diagram"). Not for Mermaid diagrams inside docs, sequence diagrams or ERDs.
license: MIT
metadata:
  version: 1.1.0
---

# Isometric architecture

You read the project and write a JSON spec; `scripts/iso.py` draws it. Never draw the SVG by hand and never edit the generated HTML. `SKILL` below is this skill's folder.

## Steps

1. **Read the real architecture first**: infrastructure docs, ADRs, Terraform/CDK/compose, or what the user tells you. Draw only what a source supports. If the environment is planned and not built, say so in `subtitle`.
2. **Write `<name>.json`** next to where the output goes. Ask where only if the project gives no hint; never commit it unless asked. Start from `SKILL/examples/web-app.json` for the format; `online-store.json` is a full-size one.
3. **Find icons**: `python3 SKILL/scripts/iso.py icons <term>`. Never guess an icon name. The first time on a machine it asks for `iso.py setup`, which downloads the AWS icon set (3 MB, pinned and hash-checked) to the user's cache; tell the user before you run it.
4. **Build**: `python3 SKILL/scripts/iso.py build <name>.json <name>.html`. Fix every error, and every warning unless you can say why it is fine.
5. **Check**: `python3 SKILL/scripts/iso.py check <name>.html <scratch-dir>/shots --png <name>.png`. It needs Playwright for Python and Chrome; without them, say the visual check was not done.
6. **Look at the screenshots** (`full-hd-0.png`, `laptop-0.png` and one per flow). The tool does not see everything: look for crossed or misleading arrows, names over blocks, and large empty areas. Fix the JSON and repeat from step 4 until clean. Do not skip this: it is what makes the result good.
7. **Hand over** the HTML and PNG paths, what you simplified or left out, and anything a source did not settle.

## Layout

The board is a grid seen from above: `x` grows towards the lower right of the screen, `y` towards the lower left. `at` is the piece's back corner; a piece is 1.5 x 1.5.

- **Run the main request along x**, on one shared `y`: users (negative x) → edge → load balancer → compute → database. Straight arrows read best, so align centres before reaching for `via`.
- **Leave 3 to 3.6 units between neighbours**, 2.3 at the least, so the names fit.
- **Zones are nested rectangles**, listed outermost first. A zone's label sits on its lower-left edge: leave about 2.5 units after the last piece there, or move it with `labelX`.
- **Regional services** go in a band behind the network (negative y), **storage** in a band in front (high y), and third parties outside the account.
- Pieces an edge reaches from behind (from lower x or lower y) need about 0.9 free units before them, or they hide the arrow head.
- **There is no limit on pieces.** Past about 30 the full view gets crowded on a laptop, so say it once and ask whether the user wants one large diagram to zoom and pan, or one per area. If they want it large, or already asked for it, build it whole: never split, merge or drop pieces on your own. In a large one, give every area its flow, since flows zoom in and stay readable.

## Spec

Top level: `title`, `subtitle`, `lang` (`es` or `en`, for the page's own buttons), `zones`, `pieces`, `edges`, `flows`. Unknown fields are errors.

- **zone**: `id`, `rect` `[x0, y0, x1, y1]`, `label`, `labelX`, `style`: `account`, `network`, `az`, `private`, `public`, `compute`, or a plain tint `purple`, `pink`, `green`, `gray`.
- **piece**: `id`, `name` (under 20 characters), `sub` (what it is, in two or three words), `text` (one or two plain sentences, shown on click), `category`, `at`, `zone` (checked for containment), `icon`, `shape`: `box` (default), `cylinder` for data stores, `long` with `length` along y for load balancers, `person` (no icon). `color` only for a third party's brand.
  - `category`: `network`, `compute`, `database`, `storage`, `security`, `integration`, `ai`, `external`. It sets the colour and the category filter.
  - `icon`: an AWS icon name, `glyph:<name>` for generic things, or `file:<path.svg>` relative to the spec for Azure, GCP or a product logo.
- **edge**: `from`, `to` (a piece, or a zone when the whole group connects), `via` (corner points `[x, y]`), `category` (colour; defaults to the target's), `id` (defaults to `from-to`). Draw the arrow in the direction the request goes.
- **flow**: `name` (one word, for the button), `title`, `steps` `[{text, edges, pieces}]`, `pieces` to keep lit throughout. Three to six flows of two to five steps, each telling one story someone in the meeting would ask about.

Write names and texts in the user's language, for someone who did not build the system. Leave out costs, account ids, internal hostnames and secrets unless the user asks for them: the file gets forwarded.

## Presenting

Tell the user once: buttons or keys `1`-`9` open a flow, the arrows or a presentation clicker step through it, `0` shows everything, `F` is full screen, a click on a piece explains it. The file works offline.
