# Autopilot app — moved

The Autopilot app now lives in its own public repository:

**https://github.com/bcroner/Autopilot-App**

It moved there on 2026-09-19. Its history before the move stays in this repository's git
log.

Edit it there, not here, so there is only ever one copy.

## Connecting it to this repository's harness

The public app is written to stand on its own, so it doesn't mention the private harness
here. To run a task the app produces through this repository's overnight harness, save the
downloaded task file into the venture's `tasks/` folder and dispatch it:

```bash
./scripts/dispatch.sh <venture> instances/<venture>/tasks/<task-slug>.yml
```

The app's task files use the format `scripts/lib/parse_task.awk` reads, and were verified
against it (see `templates/HARNESS.template.md` §4).
