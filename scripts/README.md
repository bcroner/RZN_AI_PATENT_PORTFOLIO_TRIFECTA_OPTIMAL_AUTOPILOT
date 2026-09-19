# Harness scripts — moved

The harness (bootstrap, dispatch, halt, judge, and the Morning Brief) now lives in the
public Autopilot Method repository:

**https://github.com/bcroner/Autopilot-Method/tree/main/scripts**

It moved there on 2026-09-19. Its history before the move stays in this repository's git
log.

Edit it there, not here, so there is only ever one copy.

## Running a private venture

The scripts find ventures in the `instances/` folder next to their own `scripts/` folder.
To run a venture that must stay private, copy the public `scripts/` folder into a private
repository alongside its `instances/<venture>/`, and dispatch from there. Don't put a
private venture in a clone of the public repository, where a push would publish it.
