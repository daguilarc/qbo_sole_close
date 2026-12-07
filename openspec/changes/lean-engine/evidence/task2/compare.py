"""Task 2 invariant comparison. Usage: compare.py PROGRAM. Exit 0 = PASS (see PASS-CONDITION.md)."""
import itertools, json, random, subprocess, sys
sys.path.insert(0, "/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry")
import qbo_sole_close as q
import test_qbo_sole_close as t

PROG = sys.argv[1]
bad = []; counts = {}


def run(*args):
    p = subprocess.run([PROG, *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def jrun(*args):
    rc, out = run(*args)
    if rc != 0:
        bad.append(("exit", args, rc, out)); return {}
    try:
        return json.loads(out)
    except ValueError:
        bad.append(("json", args, out)); return {}


def count(g):
    counts[g] = counts.get(g, 0) + 1


def old_cents(text):
    try:
        return ("ok", q.to_cents(text))
    except q.SubCentAmountError:
        return ("sub_cent", None)
    except q.AmountFormatError:
        return ("format", None)


# P1
texts = [x for x, _ in t.AmountTextTests.ACCEPTED if isinstance(x, str)] + \
        [x for x in t.AmountTextTests.REFUSED_FORMAT if isinstance(x, str)] + \
        ["100.005", "-50.005", "0.005", "100.000", "1.00000"]
rnd = random.Random(20261207)
alpha = "0123456789-.. e,٣１+\n$"
texts += ["".join(rnd.choice(alpha) for _ in range(rnd.randint(0, 8))) for _ in range(20000)]
kinds = {"ok": 0, "sub_cent": 0, "format": 0}
for x in texts:
    kind, c = old_cents(x)
    kinds[kind] += 1; count("P1")
    out = jrun("amount", x)
    want = ({"cents": c, "text": q.dollars(c), "draw_needs_confirmation": c > 0} if kind == "ok"
            else {"error": kind, "field": "amount", "text": x})
    count("E1")
    if out != want:
        bad.append(("P1/E1", x, out, want))
print("P1 outcome mix of old to_cents:", kinds)

# P2
vals = sorted({0, 1, -1, 2, 5, 100, 12345, 5000000, 10**12 + 7, -10**12 - 7})
def old_plan(re_c, draw_c, cap_c):
    try:
        lines = q.plan_closing_entry(re_c, draw_c, cap_c)
    except q.InsufficientCapitalError:
        return "insufficient", None, None
    if lines is None:
        return "nothing", None, None
    return "lines", [(l.role, l.posting, l.amount) for l in lines], q.plan_cents(re_c, draw_c, cap_c)

mix = {}
trip = set()
for re_c, cap_c in itertools.product(vals, vals):
    if re_c < 0 or cap_c < 0:
        pass
    for d in vals + [-v for v in vals] + [-re_c, -re_c - cap_c, -re_c - cap_c - 1, -re_c - cap_c + 1, -re_c + 1, -re_c - 1]:
        trip.add((re_c, d, cap_c))
for re_c, d, cap_c in sorted(trip):
    splits = [(re_c, []), (re_c - 7, ["0.07"]), (re_c + 1000, ["-10.00", "0"])]
    for base, nis in splits:
        # base text + NI texts sum to re_c
        args = ["plan", q.dollars(base), q.dollars(d), q.dollars(cap_c)] + nis
        kind, lines, p = old_plan(re_c, d, cap_c)
        out = jrun(*args); count("P2")
        mix[kind] = mix.get(kind, 0) + 1
        got_kind = out.get("outcome")
        got_lines = [(l["account"], l["side"], l["cents"]) for l in out.get("lines", [])]
        ni_c = sum(q.to_cents(n) for n in nis)
        want_vals = {"net_income": ni_c, "retained": re_c, "draw": d, "cap": cap_c, "drawn": -d}
        count("E2")
        for k, c in want_vals.items():
            if out.get(k) != {"cents": c, "text": q.dollars(c)}:
                bad.append(("E2", args, k, out.get(k), c))
        if out.get("draw_needs_confirmation") != (d > 0):
            bad.append(("E2flag", args, out.get("draw_needs_confirmation")))
        for l in out.get("lines", []):
            if l.get("text") != q.dollars(l["cents"]):
                bad.append(("E2line", args, l))
        ok = (kind == "insufficient" and got_kind == "insufficient" and not got_lines) or \
             (kind == "nothing" and got_kind == "nothing" and not got_lines) or \
             (kind == "lines" and got_lines == lines and
              ((got_kind == "reclassify" and out["amount"] == p[1]) or
               (got_kind == "post" and (out["from_re"], out["from_cap"]) == (p[1], p[2]))))
        if not ok:
            bad.append(("P2", args, out, kind, lines))
print("P2 mix:", mix)

# P3
goods = {"ni": "0", "re": "100.00", "draw": "-50.00", "cap": "10.00"}
badtexts = ["1e2", "1.005", "NaN", "１", "1,000.00", "1.", "-.5"]
def old_first_refusal(ni, re_t, dr, cp):
    for field, tx in (("net_income", ni), ("re", re_t), ("draw", dr), ("cap", cp)):
        k, _ = old_cents(tx)
        if k != "ok":
            return k, field
    return None
combos = []
for pos in itertools.product(["ni", "re", "draw", "cap"], repeat=1):
    for b in badtexts:
        v = dict(goods); v[pos[0]] = b; combos.append(v)
for p1, p2 in itertools.combinations(["ni", "re", "draw", "cap"], 2):
    for b1, b2 in itertools.product(badtexts, badtexts):
        v = dict(goods); v[p1] = b1; v[p2] = b2; combos.append(v)
for v in combos:
    count("P3")
    want = old_first_refusal(v["ni"], v["re"], v["draw"], v["cap"])
    out = jrun("plan", v["re"], v["draw"], v["cap"], v["ni"])
    got = (out.get("error"), out.get("field"))
    texts_by_field = {"net_income": v["ni"], "re": v["re"], "draw": v["draw"], "cap": v["cap"]}
    count("E3")
    if want is None or got != want or out.get("text") != texts_by_field[want[1]]:
        bad.append(("P3", v, out, want))

# P4
eq = ["1", "2", "3"]
for draw, cap, equity, re_id, bal, conf in itertools.product(
        [None, "1", "2", "4", "5"], [None, "1", "2", "3", "5"], [eq, ["1", "2"], []], ["4", "1", "2"],
        [-500, 0, 1, 500], [True, False]):
    count("P4")
    want = q.accept(draw, cap, equity, re_id, bal, conf)
    out = jrun("accept", draw or "-", cap or "-", ",".join(equity), re_id, q.dollars(bal), "true" if conf else "false")
    if out.get("verdict") != want:
        bad.append(("P4", (draw, cap, equity, re_id, bal, conf), out, want))
# fixture ids
for ident in ["1", "2", "3", "4", "5", "99", "0", "123456789012"]:
    count("P4ids")
    if jrun("accept", ident, "7", ident + ",7", "8", "0", "false").get("verdict") != "ok":
        bad.append(("P4ids", ident))

for c in list(range(-3000, 3001)) + [10**12 + 7, -10**12 - 7, 99999999999, 123456789, 10**9 + 1, -5, 1, -1, 0, 100, 99, -99]:
    count("E4")
    if jrun("amount", q.dollars(c)).get("text") != q.dollars(c):
        bad.append(("E4", c))
print("counts:", counts)
print("mismatches:", len(bad))
for b in bad[:15]:
    print("  ", b)
need = {"P1", "P2", "P3", "P4", "P4ids", "E1", "E2", "E3", "E4"}
ok = not bad and need <= set(counts)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
