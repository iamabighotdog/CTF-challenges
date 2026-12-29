# W1neCraft

**Category:** Minecraft / Misc · **Authors:** iamabighotdog + qth24

The challenge places `W1_player` near one of several Woodland Mansions in a Minecraft 1.12.2 world. `/start` picks a target, returns us to spawn, and starts the timer. The flag is awarded when our character comes within three blocks of the hidden target. We do not need to read the flag from a file: reaching the player is the win condition.

The handout contains two useful clues: `server-template/mansion.txt` lists the seed and candidate mansions, and `server-template/mods/` contains both the challenge mod and `w1anticheat.jar`. These lead to two different ways of finding the player.

## Route 1: Randar and the mansion list

Minecraft 1.12.2 reuses `World.rand` for chunk and structure checks and for item-drop positions. Randar recovers information about that random state from the precise coordinates of dropped items. A loaded chunk near the hidden player can therefore leave a trace in data we observe at spawn. The [Randar explanation](https://github.com/spawnmason/randar-explanation/blob/master/README.md) describes the RNG reuse and recovery method in detail.

1. Join with a Forge 1.12.2 client and record with ReplayMod. Run `/start`.
2. While recording, load chunks and break blocks near spawn so the replay includes item drops with precise coordinates.
3. Process the `.mcpr` recording with the [Randar web tool](https://hobune.stream/randar/). Its output is a region, not the exact location of `W1_player`.
4. Compare that region with the candidate mansions in `server-template/mansion.txt` (or use the supplied seed in a structure viewer). Identify the mansion inside the recovered region.
5. Use `/w1tp <x> <z>` to travel to that mansion, then approach `W1_player`. The command is available to regular players, though it has a cooldown.

The key distinction is **region versus target**. Randar narrows down where a relevant chunk was loaded. The mansion list resolves that region to a likely target, and proximity to `W1_player` completes the round. One trace may contain noise; collect more item drops if the region does not distinguish the candidates.

## Route 2: Anti-cheat menu confusion

`/w1ac` opens the anti-cheat admin menu and requires permission level 4. The packet handler for inventory clicks has a weaker check. In `SessionRegistry.reviewTransaction()`, it accepts a click when `ControlPanel.isManagedInventory(player)` returns true. That function checks whether the *title of the currently open inventory* matches a known anti-cheat menu title. It does not establish that `/w1ac` opened that inventory or that the player is an operator.

The action handler then reads the clicked item's name and verifies its expected item type. A regular chest named `W1 AntiCheat`, containing a chest item named `Manage Checks`, can pass those checks. Clicking it opens a genuine anti-cheat menu for an unprivileged player.

From there, follow `Manage Checks → Speed → Punishment Commands → Add Punishment Command`. Enter a command such as `/tp <your-player-name> W1_player` when prompted. The anti-cheat stores it as a Speed punishment and later calls `executeCommand(server, expanded)`, using the server as the command sender. Triggering the Speed check runs that command and teleports us to the target, where the challenge awards the flag.

The privilege boundary fails at the inventory click handler: an attacker-controlled container title and item name are treated as proof that the click belongs to the admin UI. The later console command execution makes that confusion useful for solving the challenge.

## Result

Both routes end at the same condition: the player must approach `W1_player` while the round is active. The supplied challenge metadata records the intended flag as `W1{r4nd4r_n3v3r_l13s}`. The two routes explain why the attachment includes both a Randar-compatible 1.12.2 world and an apparently unrelated anti-cheat mod.
