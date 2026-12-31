import subprocess, time, sys, json

def inp(depth, reps):
    return "".join("position startpos\ngo depth %d trace 1\n" % depth for _ in range(reps)) + "quit\n"

def run(eng, depth, reps, core):
    t0 = time.perf_counter()
    out = subprocess.run(["taskset","-c",str(core),eng], input=inp(depth, reps), capture_output=True, text=True, timeout=600).stdout
    dt = time.perf_counter() - t0
    tot = 0; lastn = None
    for l in out.splitlines():
        w = l.split()
        if w[:2] == ["info","string"] and w[2] == str(depth): lastn = int(w[-1])
        elif w and w[0] == "bestmove" and lastn is not None: tot += lastn; lastn = None
    return tot / dt / 1e6, tot

core = 5
engines = [("/root/msun7/msun-final","machin"), ("/root/blood-default","blood-default"), ("/root/blood-best","blood-best")]
results = {}
shapes = [(7, 8, 16), (7, 32, 8), (5, 8, 16)]  # depth, reps-per-process, rounds
for depth, reps, rounds in shapes:
    for rnd in range(rounds):
        for eng, name in engines:
            nps, tot = run(eng, depth, reps, core)
            results.setdefault((depth, reps, name), []).append(nps)
            results.setdefault(("nodes", depth, reps, name), set()).add(tot)
out = {"core": core}
for k, v in results.items():
    key = "|".join(str(x) for x in k)
    out[key] = sorted(v) if isinstance(v, list) else sorted(v)
print(json.dumps(out))
