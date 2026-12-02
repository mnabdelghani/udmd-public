"""Exact finite-state checks of projection, value correction and uniformity.

Fractions are used for every probability and conditional expectation. Event
columns represent ordered information states, not positive elapsed time. For
these finite, piecewise-constant models, adjacent conditional inequalities on
every information atom imply the strong stopping-time inequalities.
"""
from __future__ import annotations

import csv
from fractions import Fraction as F
import json
from pathlib import Path


def conditional(values, probabilities, partition):
    """Conditional expectation on each atom, returned at every outcome."""
    if len(values) != len(probabilities) or len(values) != len(partition):
        raise ValueError("One value, probability and atom label per outcome required")
    probabilities = list(map(F, probabilities))
    if sum(probabilities) != 1 or any(p <= 0 for p in probabilities):
        raise ValueError("Probabilities must be strictly positive and sum to one")
    return [sum(p * F(v) for v, p, a in zip(values, probabilities, partition) if a == atom)
            / sum(p for p, a in zip(probabilities, partition) if a == atom)
            for atom in partition]


def check_process(paths, probabilities, partitions):
    """Check adaptation, conditional increments and pathwise monotonicity."""
    columns = [list(map(F, col)) for col in zip(*paths)]
    if len(columns) != len(partitions):
        raise ValueError("A partition is required for each event state")
    for previous, following in zip(partitions, partitions[1:]):
        if any(following[i] == following[j] and previous[i] != previous[j]
               for i in range(len(paths)) for j in range(len(paths))):
            raise ValueError("Information partitions must be increasing")
    adapted = all(conditional(col, probabilities, part) == col
                  for col, part in zip(columns, partitions))
    increments = [[future - present for future, present in
                   zip(conditional(columns[i+1], probabilities, partitions[i]), columns[i])]
                  for i in range(len(columns)-1)]
    flat = [x for row in increments for x in row]
    return {"adapted": adapted,
            "submartingale": adapted and all(x >= 0 for x in flat),
            "supermartingale": adapted and all(x <= 0 for x in flat),
            "martingale": adapted and all(x == 0 for x in flat),
            "increasing": all(b >= a for path in paths for a, b in zip(path, path[1:])),
            "conditional_increments": [[str(x) for x in row] for row in increments]}


def enumerate_examples():
    fair = [F(1, 2), F(1, 2)]
    delayed = [[0, 0], [0, 0], [0, 1]]
    immediate = [[0, 0], [0, 1], [0, 1]]
    cases = []

    def add(name, law, states, probabilities, partitions, cost, value, gain,
            lifted_cost, projected_cost, correction, initial):
        checks = {"cost": check_process(cost, probabilities, partitions),
                  "value": check_process(value, probabilities, partitions),
                  "gain": check_process(gain, probabilities, partitions)}
        balance = all(F(y) + F(c) == F(initial) + F(j)
                      for ys, cs, js in zip(value, cost, gain)
                      for y, c, j in zip(ys, cs, js))
        projection = all(F(c) == F(d) - F(k)
                         for cs, ds, ks in zip(cost, projected_cost, correction)
                         for c, d, k in zip(cs, ds, ks))
        lifted_value = [[v[0], v[2], v[2]] for v in value]
        for i, part in enumerate(partitions):
            assert conditional([c[i] for c in lifted_cost], probabilities, part) == [F(d[i]) for d in projected_cost]
            projected_value = conditional([v[i] for v in lifted_value], probabilities, part)
            assert [F(v[i])-p for v, p in zip(value, projected_value)] == [F(k[i]) for k in correction]
        jumps = [{"left": F(c[1])-F(c[0]), "right": F(c[2])-F(c[1]),
                  "lifted": F(cp[1])-F(cp[0])}
                 for c, cp in zip(cost, lifted_cost)]
        assert balance and projection
        assert all(j["left"]+j["right"] == j["lifted"] >= 0 for j in jumps)
        assert checks["cost"]["submartingale"]
        assert checks["value"]["supermartingale"] and checks["gain"]["martingale"]
        cases.append({"case": name, "law": law, "states": states,
                      "probabilities": list(map(str, probabilities)), "cost": cost,
                      "value": value, "gain": gain, "lifted_cost": lifted_cost,
                      "projected_cost": projected_cost, "correction": correction,
                      "jumps": jumps, "checks": checks,
                      "balance_exact": balance, "projection_exact": projection})

    add("negative_right", "Q", [0, 2], fair, delayed,
        [[0, 1, 0], [0, 1, 2]], [[2, 1, 1], [2, 1, 1]],
        [[0, 0, -1], [0, 0, 1]], [[0, 0, 0], [0, 2, 2]],
        [[0, 1, 0], [0, 1, 2]], [[0, 0, 0], [0, 0, 0]], 2)
    add("negative_left", "Q", [-1, 1], fair, immediate,
        [[0, 1, 1], [0, -1, 1]], [[1, 0, 0], [1, 2, 0]],
        [[0, 0, 0], [0, 0, 0]], [[0, 1, 1], [0, 1, 1]],
        [[0, 1, 1], [0, 1, 1]], [[0, 0, 0], [0, 2, 0]], 1)
    uniform_cost = [[0, 0, 2], [0, 0, 1], [0, 0, 2]]
    uniform_value = [[3, 3, 0], [3, 3, 2], [3, 3, 2]]
    uniform_gain = [[0, 0, -1], [0, 0, 0], [0, 0, 1]]
    for q in [F(1, 8), F(1, 4), F(3, 8)]:
        d = 1 + 2*q
        add("common_consumption", f"Q(q={q})", [-1, 0, 1], [q, 1-2*q, q],
            [[0, 0, 0], [0, 0, 0], [0, 1, 2]],
            uniform_cost, uniform_value, uniform_gain,
            [[0, 2, 2], [0, 1, 1], [0, 2, 2]],
            [[0, d, 2], [0, d, 1], [0, d, 2]], [[0, d, 0]]*3, 3)
    # The same identity under P; closedness of the gain is not asserted there.
    p_checks = check_process(uniform_gain, [F(1,4), F(1,4), F(1,2)],
                             [[0,0,0], [0,0,0], [0,1,2]])
    assert not p_checks["martingale"]

    # Example in the filtering section: observation before cost, after cost but
    # before revelation, and after revelation. The deterministic compensator is
    # constant during the revelation; the martingale then moves by ±1.
    filtering = {"states": [0, 2], "probabilities": ["1/2", "1/2"],
                 "projected_cost": [[0, 1, 0], [0, 1, 2]],
                 "compensator": [[0, 1, 1], [0, 1, 1]],
                 "martingale": [[0, 0, -1], [0, 0, 1]],
                 "filtered_value": [[2, 1, 2], [2, 1, 0]]}
    filtering["checks"] = {
        "projected_cost": check_process(filtering["projected_cost"], fair, delayed),
        "compensator": check_process(filtering["compensator"], fair, delayed),
        "martingale": check_process(filtering["martingale"], fair, delayed),
        "filtered_value": check_process(filtering["filtered_value"], fair, delayed)}
    assert filtering["checks"]["martingale"]["martingale"]
    assert filtering["checks"]["compensator"]["increasing"]
    assert filtering["checks"]["filtered_value"]["supermartingale"]
    assert not filtering["checks"]["projected_cost"]["increasing"]
    for d, b, n, v in zip(filtering["projected_cost"], filtering["compensator"],
                           filtering["martingale"], filtering["filtered_value"]):
        assert all(dd == bb+nn and vv == 2-nn-bb for dd, bb, nn, vv in zip(d,b,n,v))
    return {"arithmetic": "exact rational", "cases": cases,
            "reference_law_gain": p_checks, "delayed_filtering": filtering}


def write_exact(output: Path):
    result = enumerate_examples()
    (output/"results").mkdir(parents=True, exist_ok=True)
    (output/"tables").mkdir(parents=True, exist_ok=True)
    (output/"results/exact_examples.json").write_text(
        json.dumps(result, indent=2, default=str)+"\n", encoding="utf-8")
    rows = []
    for case in result["cases"]:
        for i, state in enumerate(case["states"]):
            rows.append({"case": case["case"], "law": case["law"], "state": state,
                         "probability": case["probabilities"][i],
                         "C_before": case["cost"][i][0], "C_at": case["cost"][i][1],
                         "C_after": case["cost"][i][2],
                         "left_jump": case["jumps"][i]["left"],
                         "right_jump": case["jumps"][i]["right"],
                         "lifted_jump": case["jumps"][i]["lifted"],
                         "projected_at": case["projected_cost"][i][1],
                         "K_at": case["correction"][i][1]})
    with (output/"tables/exact_examples.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    selected = [rows[0], rows[3], rows[5]]
    names = ["Negative right jump", "Negative left jump", "Increasing common cost"]
    lines = ["% Generated exact finite-state values; do not edit.",
             r"\begin{tabular}{lrrrrr}\toprule",
             r"Case & $C_{1-}$ & $C_1$ & $C_{1+}$ & $\Delta C_1$ & $\Delta^+C_1$\\\midrule"]
    for name, row in zip(names, selected):
        lines.append(name+" & "+" & ".join(str(row[k]) for k in
                     ["C_before","C_at","C_after","left_jump","right_jump"])+r"\\")
    lines += [r"\bottomrule\end{tabular}"]
    (output/"tables/exact_examples.tex").write_text("\n".join(lines)+"\n", encoding="utf-8")
    return result
