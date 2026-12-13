# 3D modeling workspace

## How we work
The deliverable is the **3D model in SolidCraft**. The sketchboard is a helper, not an output:
- The user guides with drawings + text on the board; read `sketchboard/boards/main/snapshot.png` when they refer to it.
- Build directly in 3D. Don't draw each step or mirror progress on the board.
- Use the board only when it genuinely helps: testing an idea before modeling, explaining something hard to say in
  words, or answering a question that is clearer as a picture (`node sketchboard/cli.mjs draw` for diagrams).

## Sketchboard (shared drawing board with the user)
`sketchboard/` is a drawing board shared with the user (Excalidraw on http://localhost:4747, state on disk).
- Start it if needed: `cd sketchboard && npm start` (check `curl -s localhost:4747/api/boards` first).
- See what the user drew: Read `sketchboard/boards/<board>/snapshot.png` (default board `main`); `node cli.mjs list` for element coords.
- Draw/annotate: `node sketchboard/cli.mjs ...` (see sketchboard/README.md). Use `--px` to target pixel coords
  you read off snapshot.png. Put 3D renders/screenshots on the board with `cli.mjs image <file>`.
- Your marks default to violet; the user's are other colors.

## SolidCraft (live CAD app)
The user models in SolidCraft. It must be running with a control port: `open -a SolidCraft --args --control 7878`
(check with `nc -z 127.0.0.1 7878`).
- MCP: `.mcp.json` registers `solidcraft-live` (drives the open app; the user watches the viewport). Before modeling,
  read SolidCraft's skill guides (`skill_reference` tool, or `solidcraft-cli skill solidcraft-modeling`).
- No MCP tools loaded? Use the bridge: `node sketchboard/sc.mjs tools | call <tool> '<json>'`.
- Put the current model on the sketchboard: `node sketchboard/sc.mjs shot --label "..." ['{"view":"front"}']`.
- Don't change the user's design without being asked; screenshots/inspect/measure are fine.
