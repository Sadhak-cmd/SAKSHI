from backend.analysis.damage import analyse_claim
# for pid in ["P1", "P2", "P3"]:
#     a = analyse_claim(pid, "data_fixture")
#     print(pid, a["signal"], round(a["D"], 3), round(a["ci_low"], 3), round(a["ci_high"], 3))
#     print("   ", a["reasons"])

for c in [f"C{i}" for i in range(1, 9)]:
    print(c, analyse_claim(c, "data_fixture")["signal"])