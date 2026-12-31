"""compare.py variant: diffs two fast engines step-for-step at any depth.
usage: compare7.py SUNFISH_DIR ENGINE_A ENGINE_B GAMES DEPTH [SEED]"""
import random, subprocess, sys
sys.path.insert(0, sys.argv[1])
import sunfish

def start_engine(path):
    return subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def port(engine, moves, depth):
    engine.stdin.write(f"position startpos moves {' '.join(moves)}\ngo depth {depth} trace 1\n")
    engine.stdin.flush()
    steps = []
    while True:
        words = engine.stdout.readline().split()
        if words[0] == "bestmove":
            return steps
        if words[:2] == ["info", "string"]:
            steps.append(tuple(words[2:]))

def replayed(moves):
    history = [sunfish.Position(sunfish.initial, 0, (True, True), (True, True), 0, 0)]
    for n, text in enumerate(moves):
        i, j = sunfish.parse(text[:2]), sunfish.parse(text[2:4])
        i, j = (119 - i, 119 - j) if n % 2 else (i, j)
        history.append(history[-1].move(sunfish.Move(i, j, text[4:].upper())))
    return history

if __name__ == "__main__":
    ea, eb = start_engine(sys.argv[2]), start_engine(sys.argv[3])
    games, depth, rng = int(sys.argv[4]), int(sys.argv[5]), random.Random(int(sys.argv[6]) if len(sys.argv) > 6 else 1)
    searches = steps = nodes = diff = 0
    for game in range(games):
        for e in (ea, eb):
            e.stdin.write("ucinewgame\n")
        ea.stdin.flush(); eb.stdin.flush()
        sunfish.pst["K"] = sunfish.K_MID
        searcher, moves = sunfish.Searcher(), []
        for ply in range(rng.randrange(20, 160)):
            here = replayed(moves)[-1]
            if here.score <= -sunfish.MATE_LOWER:
                break
            gen = list(here.gen_moves())
            if not gen:
                break
            m = rng.choice(gen)
            i, j = (119 - m.i, 119 - m.j) if len(moves) % 2 else (m.i, m.j)
            moves.append(sunfish.render(i) + sunfish.render(j) + m.prom.lower())
            sa = port(ea, moves, depth)
            sb = port(eb, moves, depth)
            searches += 1
            steps += len(sa)
            if sa != sb:
                diff += 1
                if diff <= 3:
                    print("DIFF game", game, "ply", ply, "moves", " ".join(moves))
                    for x, y in zip(sa, sb):
                        if x != y:
                            print("  A:", x, " B:", y)
                            break
                    print("  lenA", len(sa), "lenB", len(sb), "lastA", sa[-1] if sa else None, "lastB", sb[-1] if sb else None)
            if sa:
                nodes += int(sa[-1][-1])
        print(f"game {game} done, {searches} searches so far, {diff} diffs", file=sys.stderr)
    print(f"{searches} searches in {games} games, {steps} steps: {diff} different")
