import sys, subprocess, json, random, time
sys.path.insert(0, "/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry")
import qbo_sole_close as q
import test_qbo_sole_close as t
EXE = "/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry/formal/.lake/build/bin/qbo_rule"
def py(x):
    try: return ("cents", q.to_cents(x))
    except q.SubCentAmountError: return ("sub_cent", None)
    except q.AmountFormatError: return ("format", None)
def lean(text):
    out = subprocess.run([EXE, "amount", text], capture_output=True, text=True)
    assert out.returncode == 0, (text, out)
    j = json.loads(out.stdout)
    return ("cents", j["cents"]) if "cents" in j else (j["error"], None)
def cmp(inputs, label):
    bad = 0
    for x in inputs:
        a = py(x); b = lean("" if x is None else x)
        if a != b: bad += 1; print("MISMATCH", repr(x), a, b)
    print(f"{label}: {len(inputs)} inputs, {bad} mismatches")
A = [x for x, _ in t.AmountTextTests.ACCEPTED]
strs = [x for x in t.AmountTextTests.REFUSED_FORMAT if isinstance(x, str)]
nonstr = [x for x in t.AmountTextTests.REFUSED_FORMAT if not isinstance(x, str)]
cmp(A, "ACCEPTED"); cmp(strs, "REFUSED_FORMAT (str)")
print("non-str inputs (cannot be passed as program argument):", nonstr, [py(x) for x in nonstr])
for x, c in t.AmountTextTests.ACCEPTED:  # also against the test's expected cents
    assert lean("" if x is None else x) == ("cents", c), x
print("ACCEPTED expected cents all equal Lean's")
for x in ["1.234", "1.2345678", "-0.001", "0.000", "00.123", "1.", "1.2.3", "-1.234 ", "1.2e3", "١.23", "1.٢٣٤"]:
    a, b = py(x), lean(x)
    print(repr(x), a, b, "OK" if a == b else "MISMATCH")
random.seed(20261206)
alpha = list("0123456789") * 3 + list(".-+ eE,_\n$()") + ["٣", "１", "−"]
fz = ["".join(random.choice(alpha) for _ in range(random.randint(0, 7))) for _ in range(6000)]
t0 = time.time(); cmp(fz, "random fuzz (seed 20261206)"); print("kinds:", {k: sum(py(x)[0] == k for x in fz) for k in ("cents", "sub_cent", "format")}, round(time.time() - t0, 1), "s")
