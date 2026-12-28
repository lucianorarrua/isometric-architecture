# isometric-architecture

An agent skill that draws your architecture as an interactive isometric diagram: AWS out of the box, and any other cloud, on-premises or product setup with generic icons or your own. Your coding agent reads the project (infrastructure docs, Terraform, compose files, or what you tell it) and produces one HTML file you can open in a meeting.

![Walking through the guided flows of a fictional online store](docs/demo.gif)

## Why

Mermaid is great inside a README and hard to present: you end up zooming into a Markdown preview. Visual editors look good, but someone has to drag every box and keep them up to date.

Here the agent does the drawing. It writes a small JSON spec, and a deterministic renderer turns it into the picture. The spec lives next to your code, so a change to the architecture is a one-line request.

## What you get

- **One self-contained HTML file.** Works offline, no server, no external requests. Plus a 4K PNG for slides.
- **Networks, compute, storage and data at a glance**, with nested zones and the official AWS icons.
- **Guided flows.** Each one lights up a path, frames it and explains it step by step, from the keyboard or a presentation remote.
- **Detail on demand.** Click a piece to see what it does and what it connects to, or filter by category.
- **Checked before you see it.** The tool rejects broken specs, warns about hidden arrows and covered labels, and takes screenshots for the agent to review.

![The full diagram of the fictional online store](docs/online-store.png)

## Install

You need Python 3.10 or later. The visual check also needs Chrome and Playwright (`pip install playwright`); without them the diagram is still built, but not reviewed on screen.

**Claude Code, as a plugin:**

```
/plugin marketplace add lucianorarrua/isometric-architecture
/plugin install isometric-architecture@isometric-architecture
```

**Any agent that supports [Agent Skills](https://agentskills.io), with the skills CLI:**

```bash
npx skills add lucianorarrua/isometric-architecture
```

**By hand:**

```bash
git clone https://github.com/lucianorarrua/isometric-architecture
cp -r isometric-architecture/skills/isometric-architecture ~/.claude/skills/
```

The first diagram downloads the AWS icon set (3 MB) to `~/.cache/isometric-architecture`. The version is pinned and its hash verified.

## Use

Ask in plain language, in any project:

> Draw the AWS architecture of this project

> Add a WAF in front of the API to the production diagram

> Make a diagram of our staging environment I can present on Monday

You get `<name>.json` (the source), `<name>.html` and `<name>.png`.

| In the page | |
| --- | --- |
| `1` to `9` | open a flow |
| `→` `←`, or a presentation remote | next and previous step |
| `0` / `F` | show everything / full screen |
| `Esc` | close the detail or leave the flow |
| click, drag, wheel, pinch | detail, move and zoom |

## How it works

```
your docs, Terraform, compose…  →  agent  →  spec.json  →  iso.py  →  diagram.html + .png
                                     ↑                        │
                                     └── errors, warnings, screenshots
```

The agent decides what matters and where it goes. The renderer owns everything visual, so results are consistent and the same spec always gives the same HTML. A spec looks like this:

```json
{
  "title": "Example shop",
  "zones": [
    { "id": "vpc", "style": "network", "rect": [-0.5, -0.5, 9, 4.5], "label": "VPC" }
  ],
  "pieces": [
    { "id": "api", "name": "API", "sub": "2 tasks", "category": "compute", "icon": "AWSFargate", "at": [0.5, 0.5], "zone": "vpc" },
    { "id": "db", "name": "PostgreSQL", "category": "database", "shape": "cylinder", "icon": "AmazonRDS", "at": [6, 0.5], "zone": "vpc" }
  ],
  "edges": [{ "from": "api", "to": "db" }],
  "flows": [
    { "name": "Read", "title": "The API reads an order", "steps": [{ "text": "It queries PostgreSQL.", "edges": ["api-db"] }] }
  ]
}
```

The full format is in [`SKILL.md`](skills/isometric-architecture/SKILL.md#spec), and there are two complete specs in [`examples/`](skills/isometric-architecture/examples).

You can also run the tool yourself:

```bash
cd skills/isometric-architecture
python3 scripts/iso.py setup
python3 scripts/iso.py icons load balancer
python3 scripts/iso.py build examples/online-store.json store.html
python3 scripts/iso.py check store.html shots --png store.png
```

## Limits

- There is no maximum size, but past about 30 pieces the full view gets crowded on a laptop and you move around by zooming and panning. The agent tells you and asks before going on. Guided flows stay readable at any size, because they zoom in. Tested with 500 pieces, where zooming the full view is noticeably less smooth.
- The renderer is not tied to a cloud, but AWS is the only provider whose icons it fetches for you. Generic icons (server, database, app, phone and others) are built in. For Azure, Google Cloud, Kubernetes or a product logo, point a piece at your own SVG with `"icon": "file:logo.svg"`.
- The agent places the pieces, so a new diagram takes a couple of review rounds.
- The page's own buttons are available in English and Spanish (`"lang"`). Your names and texts can be in any language.
- The HTML contains everything you wrote in the spec. Review it before sending it outside your team.

## Development

```bash
python3 skills/isometric-architecture/scripts/iso.py setup
python3 -m unittest discover -s tests
```

The renderer is one Python file with no dependencies, and the page is one HTML template with no build step. Releases follow [semantic versioning](CHANGELOG.md).

## License

[MIT](LICENSE). The bundled Inter font is under the [SIL Open Font License](skills/isometric-architecture/assets/inter-LICENSE.txt). AWS icons belong to Amazon Web Services and are not included in this repository; they are downloaded from the [`aws-icons`](https://www.npmjs.com/package/aws-icons) package for use in diagrams. This project is not affiliated with AWS.
