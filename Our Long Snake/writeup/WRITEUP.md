# Our Long Snake - solution

## Observation

The arena does not reveal either current body after turn zero. This is still enough to
reconstruct the game. Store both initial bodies and headings. On every call, advance
our body using the action returned on the previous call and advance the opponent using
`state.last_opponent_action`.

Compare each next head with the previous apple set before removing a tail. If the head
entered an old apple cell, prepend the head without popping the tail. Otherwise prepend
the head and remove the tail. Apply the same collision rules as the server so a dead
opponent is no longer advanced.

## Routing

`solve.py` evaluates straight, left, and right every turn. Immediate wall and body
collisions are rejected first. For each surviving action it builds the resulting body
and computes:

1. BFS distance and reachable space from the candidate head.
2. A time-aware route through body cells that will be released by the moving tail.
3. Distance races to every apple for both snakes.
4. Reachable territory, number of exits, and whether the new head can still reach its
   own tail.

The apple term favors short routes but penalizes apples the opponent reaches first.
Space, territory, exits, and tail reachability prevent a locally attractive move from
entering a pocket that cannot contain the growing snake.

## Simultaneous turns

The opponent has at most three next cells. The bot enumerates them and assigns a high
cost to losing head-on collisions. It also predicts the opponent's preferred move using
the same apple, space, territory, and tail-access features. When our snake is longer,
an intentional equal-cell collision can be favorable; when it is not longer, the same
move is heavily penalized.

This policy is not tied to a seed and uses no unavailable state. Its only persistent
information is reconstructed from the public ABI.

## Running

Upload `solve.py` from the dashboard or Practice page. The same file can be tested
locally by submitting it against both built-in opponents across multiple seeds and both
starting sides.

## Deployment notes

This is one shared KOTH arena, not a per-team instance challenge. Every team must use
the same tournament state, bracket and rating table. Deploy the server image once and
publish its port 8080 as challenge port 1337.

The arena starts a restricted Docker container for each submitted bot. Mount the host
Docker socket at `/var/run/docker.sock` and persist these directories:

- `/opt/our-long-snake/app/data`
- `/opt/our-long-snake/app/submissions`

Set `OLS_ADMIN_TOKEN` and `OLS_TEAM_OWNER_TOKEN` to separate random values. To publish
scores automatically, also set `RET2SHELL_URL`, `RET2SHELL_GAME_ID`, and
`RET2SHELL_ADMIN_TOKEN`. These variables also switch login to Ret2Shell access tokens;
the arena stores only its own exchanged session tokens and links scores by Ret2Shell
team ID. No `FLAG` variable is used by this challenge.
