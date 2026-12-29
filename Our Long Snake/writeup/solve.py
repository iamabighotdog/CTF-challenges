from collections import deque
import heapq


WIDTH = 25
HEIGHT = 25
INF = WIDTH * HEIGHT + 1
DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))

self_body = None
opponent_body = None
self_direction = None
opponent_direction = None
self_action = 0
previous_apples = set()
opponent_alive = True


def turn(direction, action):
    if action == 1:
        return (direction - 1) % 4
    if action == 2:
        return (direction + 1) % 4
    return direction


def move(cell, direction):
    dx, dy = DIRECTIONS[direction]
    return cell[0] + dx, cell[1] + dy


def inside(cell):
    return 0 <= cell[0] < WIDTH and 0 <= cell[1] < HEIGHT


def body_direction(body):
    head, neck = body[:2]
    return DIRECTIONS.index((head[0] - neck[0], head[1] - neck[1]))


def sync(state):
    global self_body, opponent_body, self_direction, opponent_direction
    global previous_apples, opponent_alive

    apples = set(state.apples)
    if self_body is None:
        self_body = list(state.initial_self_body)
        opponent_body = list(state.initial_opponent_body)
        self_direction = body_direction(self_body)
        opponent_direction = body_direction(opponent_body)
        previous_apples = apples
        return

    opponent_action = state.last_opponent_action
    if opponent_action is None:
        opponent_action = 0
    new_self_direction = turn(self_direction, self_action)
    new_opponent_direction = turn(opponent_direction, opponent_action)
    old_self_head = self_body[0]
    old_opponent_head = opponent_body[0]
    next_self_head = move(old_self_head, new_self_direction)
    next_opponent_head = move(old_opponent_head, new_opponent_direction)
    self_eats = next_self_head in previous_apples
    opponent_eats = next_opponent_head in previous_apples

    occupied = {}
    for owner, body in enumerate((self_body, opponent_body)):
        for cell in body:
            occupied[cell] = owner
    if not self_eats and occupied.get(self_body[-1]) == 0:
        del occupied[self_body[-1]]
    if opponent_alive and not opponent_eats and occupied.get(opponent_body[-1]) == 1:
        del occupied[opponent_body[-1]]

    self_dead = not inside(next_self_head) or next_self_head in occupied
    opponent_dead = (
        not opponent_alive
        or not inside(next_opponent_head)
        or next_opponent_head in occupied
    )
    if not self_dead and not opponent_dead:
        if next_self_head == next_opponent_head or (
            next_self_head == old_opponent_head and next_opponent_head == old_self_head
        ):
            self_dead = True
            opponent_dead = True

    self_direction = new_self_direction
    opponent_direction = new_opponent_direction
    if not self_dead:
        self_body.insert(0, next_self_head)
        if not self_eats:
            self_body.pop()
    if not opponent_dead:
        opponent_body.insert(0, next_opponent_head)
        if not opponent_eats:
            opponent_body.pop()
    opponent_alive = not opponent_dead
    previous_apples = apples


def distance_map(start, blocked):
    occupied = set(blocked)
    occupied.discard(start)
    distances = {start: 0}
    queue = deque((start,))
    while queue:
        x, y = queue.popleft()
        distance = distances[(x, y)] + 1
        for candidate in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
            if inside(candidate) and candidate not in occupied and candidate not in distances:
                distances[candidate] = distance
                queue.append(candidate)
    return distances


def temporal_distance(start, goals, blocked, moving_body=()):
    goals = set(goals)
    if start in goals:
        return 0
    occupied = set(blocked)
    occupied.discard(start)
    release = {cell: len(moving_body) - index for index, cell in enumerate(moving_body)}
    fixed = occupied - set(release)
    best = {start: 0}
    queue = [(0, start)]
    while queue:
        distance, cell = heapq.heappop(queue)
        if distance != best.get(cell):
            continue
        if cell in goals:
            return distance
        next_distance = distance + 1
        x, y = cell
        for candidate in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
            if (
                not inside(candidate)
                or candidate in fixed
                or next_distance < release.get(candidate, 0)
            ):
                continue
            if next_distance < best.get(candidate, INF):
                best[candidate] = next_distance
                heapq.heappush(queue, (next_distance, candidate))
    return INF


def opponent_options(apples):
    if not opponent_alive:
        return ()
    options = []
    for action in (0, 1, 2):
        heading = turn(opponent_direction, action)
        target = move(opponent_body[0], heading)
        eating = target in apples
        blocked = set(self_body) | set(opponent_body)
        if not eating:
            blocked.discard(opponent_body[-1])
        if inside(target) and target not in blocked:
            options.append((target, heading, eating))
    return tuple(options)


def predicted_opponent_target(apples):
    if not opponent_alive:
        return None
    our_targets = {
        move(self_body[0], turn(self_direction, action))
        for action in (0, 1, 2)
    }
    blocked = set(self_body) | set(opponent_body)
    blocked.discard(opponent_body[-1])
    choices = []
    for action in (0, 1, 2):
        heading = turn(opponent_direction, action)
        target = move(opponent_body[0], heading)
        eating = target in apples
        lethal = not inside(target) or target in blocked or (
            eating and target == opponent_body[-1]
        )
        if lethal:
            choices.append(((1, INF, action), target))
            continue
        future_body = [target, *opponent_body] if eating else [target, *opponent_body[:-1]]
        future_blocked = set(future_body) | set(self_body)
        future_blocked.discard(target)
        distances = distance_map(target, future_blocked)
        space = len(distances)
        apple_distance = temporal_distance(target, apples, future_blocked, future_body)

        tail = future_body[-1]
        tail_blocked = set(future_blocked)
        tail_blocked.discard(tail)
        tail_distance = temporal_distance(target, (tail,), tail_blocked, future_body)
        next_blocked = set(future_blocked)
        next_blocked.discard(tail)
        exits = sum(
            inside(next_target) and next_target not in next_blocked
            for next_action in (0, 1, 2)
            for next_target in (move(target, turn(heading, next_action)),)
        )

        territory_blocked = set(future_blocked)
        territory_blocked.discard(self_body[0])
        opponent_distances = distance_map(target, territory_blocked)
        our_distances = distance_map(self_body[0], territory_blocked)
        territory = sum(
            our_distances.get(cell, INF) > distance
            for cell, distance in opponent_distances.items()
        )
        required_space = min(160, len(future_body) + 10)
        required_territory = min(120, len(future_body) + 8)
        value = (
            apple_distance * 8
            - min(space, 160) * 0.55
            + max(0, required_space - space) * 38
            + max(0, required_territory - territory) * 16
            + max(0, 2 - exits) * 95
            + (tail_distance >= INF) * 240
            + (target in our_targets) * (700 if len(opponent_body) <= len(self_body) else 100)
        )
        choices.append(((0, value, action), target))
    return min(choices, key=lambda item: item[0])[1]


def collision_risk(target, eating, options):
    if not options:
        return 0
    worst = 0
    for opponent_target, _, opponent_eating in options:
        occupied = set(self_body) | set(opponent_body)
        if not eating:
            occupied.discard(self_body[-1])
        if not opponent_eating:
            occupied.discard(opponent_body[-1])
        self_dead = not inside(target) or target in occupied
        opponent_dead = opponent_target in occupied
        mutual = False
        if not self_dead and not opponent_dead:
            mutual = target == opponent_target or (
                target == opponent_body[0] and opponent_target == self_body[0]
            )
        if self_dead and not opponent_dead:
            risk = 4
        elif mutual and len(self_body) < len(opponent_body):
            risk = 4
        elif mutual and len(self_body) == len(opponent_body):
            risk = 3
        elif mutual:
            risk = 1
        else:
            risk = 0
        worst = max(worst, risk)
    return worst


def evaluate(action, apples, options, predicted_target):
    heading = turn(self_direction, action)
    target = move(self_body[0], heading)
    eating = target in apples
    blocked_now = set(self_body) | set(opponent_body)
    if not eating:
        blocked_now.discard(self_body[-1])
    if not inside(target) or target in blocked_now:
        return 9, INF, action

    risk = collision_risk(target, eating, options)

    future_body = [target, *self_body] if eating else [target, *self_body[:-1]]
    fixed_opponent = set(opponent_body)
    if options and all(not option[2] for option in options):
        fixed_opponent.discard(opponent_body[-1])
    future_blocked = set(future_body) | fixed_opponent
    future_blocked.discard(target)

    self_distances = distance_map(target, future_blocked)
    space = len(self_distances)
    opponent_distances = {}
    if opponent_alive:
        territory_blocked = set(future_blocked)
        territory_blocked.discard(opponent_body[0])
        self_distances = distance_map(target, territory_blocked)
        opponent_distances = distance_map(opponent_body[0], territory_blocked)

    lead = len(self_body) - len(opponent_body)
    apple_cost = INF * 8
    for apple in apples:
        self_eta = self_distances.get(apple, INF)
        if self_eta >= INF:
            continue
        opponent_eta = opponent_distances.get(apple, INF)
        race_cost = 0
        if opponent_eta <= self_eta:
            race_cost = min(24, (self_eta - opponent_eta + 1) * 4)
        elif lead < 0:
            race_cost = -3
        apple_cost = min(apple_cost, self_eta * 8 + race_cost)
    if apple_cost >= INF * 8:
        apple_cost = temporal_distance(target, apples, future_blocked, future_body) * 8

    territory = sum(
        opponent_distances.get(cell, INF) > distance
        for cell, distance in self_distances.items()
    ) if opponent_alive else space

    tail = future_body[-1]
    tail_blocked = set(future_blocked)
    tail_blocked.discard(tail)
    tail_distance = temporal_distance(target, (tail,), tail_blocked, future_body)

    next_blocked = set(future_blocked)
    next_blocked.discard(tail)
    exits = 0
    for next_action in (0, 1, 2):
        next_target = move(target, turn(heading, next_action))
        if inside(next_target) and next_target not in next_blocked:
            exits += 1

    required_space = min(160, len(future_body) + 10)
    space_deficit = max(0, required_space - space)
    required_territory = min(120, len(future_body) + 8)
    territory_deficit = max(0, required_territory - territory)
    predicted_collision = predicted_target is not None and (
        target == predicted_target
        or (target == opponent_body[0] and predicted_target == self_body[0])
    )
    if len(self_body) <= len(opponent_body):
        head_cost = 850 if predicted_collision else (240 if risk > 0 else 0)
    else:
        head_cost = -180 if predicted_collision else (35 if risk > 0 else 0)
    chase_scale = 1.2 if lead < -5 else (0.8 if lead > 12 else 1.0)
    safety_scale = 0.85 if lead < -5 else (1.2 if lead > 12 else 1.0)

    value = (
        apple_cost * chase_scale
        - min(space, 160) * 0.55
        + space_deficit * 38 * safety_scale
        + territory_deficit * 16 * safety_scale
        + max(0, 2 - exits) * 95 * safety_scale
        + (tail_distance >= INF) * 240 * safety_scale
        + head_cost
    )
    return 0, value, action


def decide(state):
    global self_action
    sync(state)
    apples = set(state.apples)
    options = opponent_options(apples)
    predicted_target = predicted_opponent_target(apples)
    self_action = min(
        (evaluate(action, apples, options, predicted_target) for action in (0, 1, 2)),
        key=lambda item: item,
    )[2]
    return self_action
