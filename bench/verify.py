import subprocess, time, sys, json

def inp(depth, reps=6):
    return "".join("position startpos\ngo depth %d trace 1\n" % depth for _ in range(reps)) + "quit\n"

def run(eng, depth, core):
    t0 = time.perf_counter()
    out = subprocess.run(["taskset","-c",str(core),eng], input=inp(depth), capture_output=True, text=True, timeout=180).stdout
    dt = time.perf_counter() - t0
    tot = 0; lastn = None
    for l in out.splitlines():
        w = l.split()
        if w[:2] == ["info","string"] and w[2] == str(depth): lastn = int(w[-1])
        elif w and w[0] == "bestmove" and lastn is not None: tot += lastn; lastn = None
    return tot / dt / 1e6, tot

core = 5
engines = [("/root/msun6/msun-r4b","machin"), ("/root/blood-default","blood-default"), ("/root/blood-best","blood-best")]
results = {}
for depth in (7, 5):
    for rnd in range(20):
        for eng, name in engines:
            nps, tot = run(eng, depth, core)
            results.setdefault((depth,name), []).append(nps)
            if rnd == 0:
                results.setdefault(("nodes",depth,name), set()).add(tot)
out = {"core": core}
for k, v in results.items():
    key = "|".join(str(x) for x in k)
    out[key] = sorted(v)
print(json.dumps(out))
