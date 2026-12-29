# Our Long Snake: playing a game you cannot see

**Category:** King of the Hill · **Reference bot:** [`solve.py`](solve.py) · **Authors:** iamabighotdog + winky

The arena asks for one of three moves each turn: straight, left, or right. It shows every apple, but it shows both snake bodies only at turn zero. After that, the bot receives just the opponent's previous action. A bot that treats the initial bodies as the current board will soon steer into a snake it can no longer see.

The solution is to keep our own copy of the match. Once the board is reconstructed, each move becomes a choice between reaching apples, keeping room to grow, and avoiding a simultaneous collision with the other head. There is no flag string in this challenge; the submitted bot competes for KOTH points.

## What the bot actually receives

The submitted file exports `decide(state) -> 0 | 1 | 2`. The process stays alive for the match, so module-level variables can persist between calls. The useful fields are:

| Field | Meaning |
| --- | --- |
| `state.apples` | Current apple cells |
| `state.initial_self_body` | Our body at turn zero, head first |
| `state.initial_opponent_body` | Opponent body at turn zero, head first |
| `state.last_opponent_action` | Opponent's action on the previous turn; `None` initially |

The board is 25 by 25. Headings are inferred from the first two cells of each initial body. Actions are relative to that heading: `0` keeps it, `1` turns left, and `2` turns right. The match can last 1,000 turns, and each turn allows 100 ms for the decision.

This limited interface makes state reconstruction the real puzzle. The server's current body, direction, and occupied cells are never handed to the bot after the first call.

## Replaying the missing turn

At the end of every call, `solve.py` saves our returned action. On the next call, it combines that saved action with `state.last_opponent_action` to replay the turn that just happened. It also saves the **previous** apple set. That detail matters: the current set may already include a replacement apple spawned after one was eaten.

For each snake, replay follows this order:

1. Turn its old heading using the action from the previous call, then calculate the next head cell.
2. Check whether that cell was in the **old** apple set. If so, the snake grows; otherwise its tail vacates its cell during this turn.
3. Check walls and occupied cells after vacating any tails. Then check simultaneous head-on and head-swap collisions.
4. For a surviving snake, prepend the new head and remove the tail only if it did not eat. Keep a dead opponent frozen instead of advancing it on later calls.

The core update is small:

```python
new_heading = turn(old_heading, previous_action)
new_head = move(body[0], new_heading)
eating = new_head in previous_apples

if not dead:
    body.insert(0, new_head)
    if not eating:
        body.pop()
```

Collision checks must happen before that final body update. A non-growing tail is removed from the occupied-cell map first, so moving into a cell vacated on this turn can be legal. If the snake eats, its tail stays and that same move can be fatal. The implementation in `sync()` follows the server's turn order, including the two snakes moving simultaneously.

There is a useful invariant here: after `sync()` runs, the stored bodies describe the board for the **current** call, while `previous_apples` is updated to the current apple set for the **next** replay. Without that separation, an apple that respawns on a new cell can make us infer growth on the wrong turn.

## Rejecting the obvious deaths

With a reconstructed board, `decide()` evaluates all three actions. `evaluate()` first rejects a move that leaves the board or enters a body cell which will remain occupied. This is a hard rejection: it returns a first tuple element of `9`, while a legal move returns `0`. The final `min(...)` therefore considers every legal move before any immediately fatal one.

That still leaves a harder question: which legal move survives more than one turn? A shortest path to an apple can lead into a pocket with no exit, and the opponent may arrive at the same head cell on the same tick. The remaining evaluation is a weighted estimate of those future costs.

## Chasing apples without boxing ourselves in

For each candidate action, the bot builds the body it would have after that action and measures several properties of the resulting board:

| Signal | How `solve.py` uses it |
| --- | --- |
| Apple distance | Breadth-first search estimates turns to each apple. An apple the opponent can reach first gets a race penalty. |
| Reachable space | Flood fill counts cells reachable from the new head. A region smaller than the snake plus a margin gets a steep penalty. |
| Territory | Two distance maps compare which snake reaches each open cell first. Losing most of the board is a warning even if the next move is safe. |
| Exits | The bot counts legal straight, left, and right moves from the candidate head on the following turn. Few exits are expensive. |
| Tail route | A route toward our own tail is a useful escape path. No route receives an additional penalty. |

The apple estimate is not just Manhattan distance. Walls made of bodies change the shortest path, so the bot uses `distance_map()` over currently open cells. If no apple is reachable on that static board, it tries `temporal_distance()`, which permits stepping through our own body **after** the corresponding segment is expected to leave its cell:

```python
release = {
    cell: len(moving_body) - index
    for index, cell in enumerate(moving_body)
}

# A cell is usable only once its release turn has arrived.
if next_distance < release.get(candidate, 0):
    continue
```

This is an estimate, not a full future simulation: another apple could make the body grow, and the opponent can change direction. It is still more useful than treating every body cell as a permanent wall.

The weights make immediate traps costly. In `evaluate()`, each missing cell of required space adds a base cost of `38`, each missing cell of territory adds `16`, a shortage of exits adds `95` per exit, and losing the route to the tail adds `240`. Apple distance is multiplied by `8`. The length lead then scales the chase and safety terms. The bot minimizes the resulting score, so a nearby apple will usually lose to a move that preserves enough room to reach later apples.

The balance changes with the length lead. When behind by more than five segments, the bot increases its apple-chasing weight and relaxes its safety weight. When ahead by more than twelve, it does the reverse. These are heuristic thresholds in the reference bot, not guaranteed optimal settings.

## The other head moves at the same time

The opponent has only three possible actions. `opponent_options()` lists the immediately survivable targets, and `collision_risk()` asks what happens if our candidate target meets any of them. It distinguishes a loss, a tie, and a collision where our longer snake would win under the arena's mutual-crash length rule.

The bot also makes a separate prediction. `predicted_opponent_target()` scores the opponent's three actions by apple access, space, territory, exits, and tail access, then picks the cheapest-looking target. This prediction influences our score strongly: a predicted collision is expensive when we are no longer than the opponent, but can become attractive when we have a length advantage.

The two checks serve different purposes. Enumerating all three targets spots a dangerous possibility; predicting one target estimates what a sensible opponent might actually choose. Neither reveals the opponent's next action. The policy can still lose to an unexpected move, which is why it also values open space and alternate exits.

## Putting it together

The complete decision loop is:

```python
def decide(state):
    global self_action
    sync(state)
    apples = set(state.apples)
    options = opponent_options(apples)
    predicted = predicted_opponent_target(apples)
    self_action = min(
        (evaluate(action, apples, options, predicted) for action in (0, 1, 2)),
        key=lambda item: item,
    )[2]
    return self_action
```

Submit the adjacent [`solve.py`](solve.py) as a Python bot through the arena dashboard or Practice page. It uses only the fields in the player ABI, requires only the Python standard library, and keeps its reconstructed state in the bot process. Practice matches and match replays are the quickest way to inspect decisions; for a broader comparison, play both starting sides across several seeds against the built-in opponents. One favorable match is not evidence of a reliable KOTH bot.

The general lesson is that the missing bodies are recoverable because the interface supplies the actions needed to replay the previous turn. Once that hidden state is restored, good play comes from evaluating the *shape of the next board*, not simply chasing the nearest apple.

## Organizer deployment notes

This is one shared KOTH arena, not a separate instance per team. Deploy the server image once and publish its port 8080 as challenge port 1337. The arena starts restricted Docker containers for submitted bots, so the host Docker socket must be mounted at `/var/run/docker.sock`. Persist `/opt/our-long-snake/app/data` and `/opt/our-long-snake/app/submissions`.

Set `OLS_ADMIN_TOKEN` and `OLS_TEAM_OWNER_TOKEN` to separate random values. For automatic Ret2Shell score publishing, set `RET2SHELL_URL`, `RET2SHELL_GAME_ID`, and `RET2SHELL_ADMIN_TOKEN`. These settings also switch login to Ret2Shell access tokens; the arena links scores by team ID and stores its own exchanged session tokens. There is no `FLAG` variable for this challenge.
