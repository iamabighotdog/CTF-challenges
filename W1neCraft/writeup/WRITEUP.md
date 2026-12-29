# W1neCraft — two ways to find a player who isn't on the map

*Minecraft / Misc · iamabighotdog + qth24*

The task sounds wonderfully ordinary for Minecraft: join a server and find a missing player. We have five minutes after `/start`. The player is called `W1_player`, and the world is large enough that wandering around is unlikely to help.

The handout contains a Forge 1.12.2 server, a file of Woodland Mansion coordinates, and two server-side mods. One mod runs the challenge. The other calls itself an anti-cheat. The first thing to figure out is whether either one gives us a way to learn *which* mansion the server chose.

There are two answers. The intended location puzzle uses an old Minecraft RNG flaw known as Randar. The anti-cheat offers a second, rather less geographical route: a player-made chest can be mistaken for its admin interface, which lets us install a console command as a punishment.

## Looking through the handout

The player archive is [`W1neCraft.tar`](../release/W1neCraft.tar). Its interesting parts are small compared with the bundled Forge libraries:

```text
W1neCraft/server-template/mansion.txt
W1neCraft/server-template/mods/w1minecraft.jar
W1neCraft/server-template/mods/w1anticheat.jar
```

`mansion.txt` begins with a world seed and continues with candidate `(x, z)` positions. That looks almost too helpful. If we know every mansion, why is this a challenge? Because `/start` picks **one** position from that list for the current round. The file describes the search space, not the result of the random selection.

```text
# seed=3876023864849680181 range=20000-100000 blocks
-98184,-18904
-88776,-35064
...
```

The challenge mod's start path resets us to spawn, chooses a mansion, prepares its area, and moves `W1_player` there. Completion is a distance check against the stored target:

```java
player.dimension == session.dimension
    && player.getDistanceSq(
        session.target.getX() + 0.5D,
        session.target.getY(),
        session.target.getZ() + 0.5D
    ) <= 9.0D;
```

So we need to get within three blocks, not retrieve a file or guess a command argument. The archive also gives us `/w1tp <x> <z>`, which ordinary players can use, but it has a 120-second cooldown. With a 300-second round, trying the mansion list one entry at a time is a poor plan.

I inspected the JARs statically. If you want to follow the same trail, extract the two mods from the archive and open them in a Java decompiler. `javap` is enough to locate the relevant classes:

```sh
tar -xf ../release/W1neCraft.tar \
  W1neCraft/server-template/mods/w1minecraft.jar \
  W1neCraft/server-template/mods/w1anticheat.jar

javap -p -c -classpath W1neCraft/server-template/mods/w1anticheat.jar \
  w1anticheat.SessionRegistry
```

## Route one: making the server reveal a location by accident

The server version matters. In Minecraft versions through 1.12.2, `World.rand` is reused by several activities that ought not share an observable RNG state. A structure check can reset that state based on chunk coordinates. Breaking a block then places its dropped item at fractional coordinates chosen using the same RNG. Those tiny offsets are visible to a client recording entity packets.

[Randar](https://github.com/spawnmason/randar-explanation/blob/master/README.md) works backward from the observed item coordinates to an RNG state, then back to a recent chunk-related reset. That gives us a region associated with a chunk the server loaded. We do not need to reimplement the lattice math for this challenge; the [web analyzer](https://hobune.stream/randar/) accepts ReplayMod recordings.

Why should a chunk near `W1_player` be involved? `/start` prepares the selected mansion area before moving the reserved player. That creates the server-side activity Randar is looking for, even while our own client is still at spawn. The dropped items are our way of sampling the shared RNG after that activity.

The practical sequence is:

1. Record with ReplayMod on a Forge 1.12.2 client, then run `/start`.
2. Around the start of the round, break blocks near spawn to produce several item drops in the recording. Moving enough to load fresh chunks helps gather more observations.
3. Feed the `.mcpr` file to the Randar analyzer and examine the recovered regions around that time.
4. Match a plausible region against the coordinates in `mansion.txt`. If needed, use its seed in a structure viewer to check which mansion falls inside that region.
5. Teleport with `/w1tp <x> <z>`, find `W1_player` in the selected area, and approach them to satisfy the three-block check.

The important distinction is between a **Randar hit** and the **target position**. The analyzer gives a region from RNG activity; it does not print `W1_player`'s coordinates. There can also be unrelated chunk loads in a recording. The mansion list makes the noisy result useful: a region that contains one candidate is much stronger evidence than an isolated coordinate estimate. If multiple candidates fit, collect another recording rather than spending the limited teleports on guesses.

That is a neat use of the handout. Publishing the world seed and target list does not remove the puzzle; it turns Randar's approximate result into a precise decision.

## Route two: the admin menu that trusts a chest's name

The other JAR initially looks like a distraction. `w1anticheat.jar` has an admin command, `/w1ac`, whose required permission level is 4. A normal player cannot open its control panel through that command.

The control panel also handles inventory clicks. `SessionRegistry` attaches a packet handler when a player logs in and intercepts `CPacketClickWindow`. The relevant path, simplified from the mod, is:

```java
int slot = transaction.getSlotId();
if (!ControlPanel.isManagedInventory(player)) return false;
player.getServer().addScheduledTask(() -> ControlPanel.applyInventoryAction(player, slot));
return true;
```

At this point I expected `isManagedInventory` to check a server-issued menu session. It instead checks the title of the currently open chest against a list of anti-cheat menu titles. One of them is `W1 AntiCheat`. The click path does not recheck the player's permission level, the origin of the inventory, or a menu-specific window ID.

There is another check, but it is also satisfiable by a player: `applyInventoryAction` reads the clicked stack's display name and verifies that its item type matches the action. For the main menu's `Manage Checks` action, the expected item is itself a chest. We can supply both values without touching the real admin command:

```text
Placed chest title:  W1 AntiCheat
Item in that chest: chest item named Manage Checks
```

Rename two chest items with an anvil. Place the one named `W1 AntiCheat`; put the one named `Manage Checks` inside it. Open the placed chest and click the named item. The packet handler treats this as a click in the anti-cheat's main menu. It consumes the packet and opens the genuine `Manage Checks` screen. From that moment, the subsequent screens are created by the mod for us.

The useful path through those screens is `Manage Checks → Speed → Punishment Commands → Add Punishment Command`. The final button makes the mod accept the next chat message as a punishment for the `Speed` check. The original author writeup uses a teleport command of this form:

```text
/tp <your-player-name> W1_player
```

The reason this is more than a cosmetic menu bug is in the punishment runner:

```java
server.getCommandManager().executeCommand(server, expanded);
```

The sender here is the **server**, not the player who planted the chest. When the Speed check fires, the stored command runs with console authority and sends us directly to the hidden player. The command gate on `/w1ac` was real; it simply protected only one route into the same functionality.

There is a timing detail the short exploit description misses. `W1Checks` runs its punishment when the violation level reaches its threshold and then disconnects the player. The challenge session, however, remains attached to the player's UUID across logout. If the flag does not arrive before the disconnect, reconnect promptly while the round is still active. The next player tick checks proximity to the target again. This follows from the shipped mods' control flow; I have not included a fabricated live transcript or claimed that every client sees the flag before the kick.

## End state

Either route ends at the same condition: approach `W1_player` during an active round. The supplied challenge metadata gives the flag as:

```text
W1{r4nd4r_n3v3r_l13s}
```

I like that the two solutions exploit very different kinds of trust. Randar shows that a server can leak a location through apparently unrelated random item offsets. The anti-cheat shows that checking permission on an admin command is not enough when a packet handler accepts player-controlled UI labels as proof of an admin session. Both paths turn information the player *can* control or observe into the one thing the challenge tries to hide: where `W1_player` is right now.
