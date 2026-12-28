# Changelog

This project follows [Semantic Versioning](https://semver.org). A change that makes an existing spec fail to build is a major version.

## 1.1.0 - 2026-12-28

- Large diagrams are the user's choice: past about 30 pieces the agent recommends splitting and asks, instead of splitting on its own.
- Large specs build much faster (500 pieces: from about 10 seconds to 1.5).
- The docs say how to draw architectures outside AWS.

## 1.0.0 - 2026-12-28

First release.

- JSON spec for zones, pieces, edges and guided flows, drawn as one self-contained HTML file.
- Guided flows with step-by-step walking, category filter, piece detail, zoom, touch and keyboard control.
- Validation of the spec, including hidden arrow heads, covered zone labels and edges under pieces.
- Visual check with Playwright: screenshots at three sizes, a label collision report and a PNG for slides.
- AWS icons fetched once from a pinned, hash-checked package.
