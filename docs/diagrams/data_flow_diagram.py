"""Eligo data flow diagram. Run: python docs/diagrams/data_flow_diagram.py
Writes docs/diagrams/data_flow_diagram.png next to this script. Needs matplotlib."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Ellipse
W, H = 7.6, 12.8
fig = plt.figure(figsize=(W, H), dpi=220)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(-3.0, 9.8); ax.axis("off")
FS = 8.2
EDGE = "#2b6f6a"; ORANGE = "#c7781a"
nodes = {}

def section(y0, y1, title, fill, line):
    ax.add_patch(FancyBboxPatch((0.15, y0), W - 0.3, y1 - y0, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fill, ec=line, lw=1.1))
    ax.text(0.3, y1 - 0.2, title, fontsize=10, color="#222222", va="center", fontweight="bold")

def proc(key, x, y, text, w=1.45, h=0.5, fill="#d7efe9", ls="-"):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fill, ec="#444444", lw=1, ls=ls))
    ax.text(x, y, text, ha="center", va="center", fontsize=FS)
    nodes[key] = (x, y, w, h)

def ext(key, x, y, text, w=1.45, h=0.5):
    ax.add_patch(Rectangle((x - w/2, y - h/2), w, h, fc="#ffffff", ec="#444444", lw=1))
    ax.text(x, y, text, ha="center", va="center", fontsize=FS)
    nodes[key] = (x, y, w, h)

def store(key, x, y, text, w=1.45, h=0.52):
    e = 0.11
    ax.add_patch(Rectangle((x - w/2, y - h/2 + e/2), w, h - e, fc="#f2f2f2", ec="none"))
    ax.plot([x - w/2, x - w/2], [y - h/2 + e/2, y + h/2 - e/2], color="#444444", lw=1)
    ax.plot([x + w/2, x + w/2], [y - h/2 + e/2, y + h/2 - e/2], color="#444444", lw=1)
    ax.add_patch(Ellipse((x, y - h/2 + e/2), w, e, fc="#f2f2f2", ec="#444444", lw=1))
    ax.add_patch(Ellipse((x, y + h/2 - e/2), w, e, fc="#f2f2f2", ec="#444444", lw=1))
    ax.text(x, y - 0.02, text, ha="center", va="center", fontsize=FS)
    nodes[key] = (x, y, w, h)

def edge(pts, label=None, lpos=None, color=EDGE, both=False, ls="-"):
    xs, ys = zip(*pts)
    ax.plot(xs[:-1] + (xs[-1],), ys, color=color, lw=1.3, solid_capstyle="round", ls=ls)
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    d = max(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5, 1e-9)
    s = min(0.12, d)
    ax.annotate("", xy=(x2, y2), xytext=(x2 - (x2 - x1) * s / d, y2 - (y2 - y1) * s / d),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.3, mutation_scale=11))
    if both:
        (a1, b1), (a2, b2) = pts[1], pts[0]
        d0 = max(((a2 - a1) ** 2 + (b2 - b1) ** 2) ** 0.5, 1e-9)
        s0 = min(0.12, d0)
        ax.annotate("", xy=(a2, b2), xytext=(a2 - (a2 - a1) * s0 / d0, b2 - (b2 - b1) * s0 / d0),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=1.3, mutation_scale=11))
    if label:
        ax.text(lpos[0], lpos[1], label, fontsize=7.2, color="#333333", ha="left", va="center",
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.85))

L = lambda k: nodes[k][0] - nodes[k][2]/2
R = lambda k: nodes[k][0] + nodes[k][2]/2
T = lambda k: nodes[k][1] + nodes[k][3]/2
B = lambda k: nodes[k][1] - nodes[k][3]/2
X = lambda k: nodes[k][0]
Y = lambda k: nodes[k][1]

# sections
section(8.05, 9.65, "1. Ingest and reconcile", "#eef4fb", "#4b77a8")
section(6.85, 7.9, "2. Transform and audit", "#e9f5f2", "#2b6f6a")
section(3.75, 6.7, "3. Rule extraction and validation", "#f3eef9", "#6a4a9c")
section(0.75, 3.6, "4. Matching, review and application", "#fdf4e8", "#c7781a")

# section 1
ext("api", 0.95, 9.05, "ClinicalTrials.gov\nAPI v2")
proc("acq", 2.55, 9.05, "1. acquire")
store("raw", 4.1, 9.05, "raw snapshot\n+ manifest")
proc("rec", 5.65, 9.05, "2. reconcile\n(7 checks)")
store("recj", 5.65, 8.4 + 0.0, "reconcile.json", h=0.46)
ext("stats", 2.55, 8.4, "Stats endpoint\n(total count)", w=1.45, h=0.46)
# fix stats width position
# section 2
proc("fla", 4.1, 7.3, "3. flatten + audit\n(lossless split)", w=1.6)
store("pq", 6.25, 7.3, "5 Parquet tables,\naudit + cleaning log", w=1.75, h=0.56)
# section 3
ext("haiku", 0.95, 6.05, "Claude Haiku 5.5")
store("cache", 2.85, 6.05, "replay cache\n(recorded once)", w=1.35)
store("sj", 4.35, 6.05, "sample.json")
proc("samp", 6.25, 6.05, "4. sample trials\n(30; wide: 9,918)", w=1.6, fill="#e8def5")
proc("ext", 3.45, 5.0, "5. route lines + extract rules\n(contract, quote check)", w=2.3, h=0.56, fill="#e8def5")
store("cov", 1.0, 5.0, "coverage.csv\n(every line)", w=1.3)
store("rules", 3.45, 4.2, "rules.parquet", w=1.4, h=0.46)
proc("xc", 5.35, 4.2, "6. crosscheck", w=1.4, fill="#e8def5")
store("agr", 6.95, 4.2, "agreement.csv", w=1.1, h=0.46)
# section 4
ext("syn", 0.95, 3.0, "Synthea\n(fixed seeds)")
store("pat", 2.6, 3.0, "189 living patients +\nhand-checked mapping", w=1.6)
proc("mat", 4.45, 3.0, "7. match\npass / fail / unknown", w=1.6, fill="#fbe6cc")
store("res", 6.4, 3.0, "match_results\nmatch_summary", w=1.5)
ext("coord", 1.4, 1.72, "Clinical research\ncoordinator", w=1.5)
proc("app", 4.0, 1.85, "8. screening app\n(6 pages, on AWS; 30 trials)", w=1.9, fill="#fbe6cc")
proc("onto", 1.08, 2.33, "ontology (Part 3): vocab slice,\nancestors, Chroma; a person\napproves each row", w=1.75, h=0.56, fill="#fbe6cc")
ext("rev", 6.4, 1.85, "Reviewer\n(hand check)", w=1.3)
store("spot", 6.4, 1.1, "spot check + B3\n(eval_matching.md)", w=1.85, h=0.5)

# edges section 1
edge([(R("api"), 9.05), (L("acq"), 9.05)])
edge([(R("acq"), 9.05), (L("raw"), 9.05)])
edge([(R("raw"), 9.05), (L("rec"), 9.05)])
edge([(X("stats"), T("stats")), (X("acq"), B("acq"))], "same run", (X("stats") + 0.06, 8.71))
edge([(X("rec"), B("rec")), (X("recj"), T("recj"))])
# to flatten
edge([(X("raw"), B("raw")), (X("fla"), T("fla"))])
edge([(L("recj"), Y("recj")), (4.6, Y("recj")), (4.6, T("fla"))], "must pass", (4.68, 7.85))
edge([(R("fla"), 7.3), (L("pq"), 7.3)])
# section 3
edge([(X("samp"), B("pq")), (X("samp"), T("samp"))])
edge([(L("samp"), 6.05), (R("sj"), 6.05)])
edge([(R("haiku"), 6.05), (L("cache"), 6.05)], "rules (JSON)", (1.62, 6.4))
edge([(X("ext") - 1.0, T("ext")), (X("ext") - 1.0, 5.6), (1.4, 5.6), (1.4, B("haiku"))],
     "one line + prompt\n(record mode only)", (0.3, 5.42))
edge([(X("cache"), B("cache")), (X("cache"), T("ext"))], "replayed", (X("cache") + 0.05, 5.55))
edge([(X("sj"), B("sj")), (X("sj"), T("ext"))], "trial ids", (X("sj") + 0.05, 5.55))
edge([(R("pq"), 7.15), (7.18, 7.15), (7.18, 5.0), (R("ext"), 5.0)], "criteria lines", (5.3, 5.13))
edge([(L("ext"), 5.0), (R("cov"), 5.0)])
edge([(X("rules"), B("ext")), (X("rules"), T("rules"))])
edge([(R("rules"), 4.2), (L("xc"), 4.2)])
edge([(R("pq"), 7.4), (7.33, 7.4), (7.33, 4.62), (X("xc") + 0.3, 4.62), (X("xc") + 0.3, T("xc"))], "registry age, sex", (5.75, 4.75))
edge([(R("xc"), 4.2), (L("agr"), 4.2)])
# section 4
edge([(R("syn"), 3.0), (L("pat"), 3.0)])
edge([(R("pat"), 3.0), (L("mat"), 3.0)])
edge([(X("rules"), B("rules")), (X("rules"), 3.48), (X("mat") - 0.2, 3.48), (X("mat") - 0.2, T("mat"))],
     "rule lines only", (X("rules") + 0.06, 3.62))
edge([(R("mat"), 3.0), (L("res"), 3.0)])
edge([(R("onto"), Y("onto")), (X("pat"), Y("onto")), (X("pat"), B("pat"))], "mapping", (X("pat") + 0.06, 2.55))
edge([(X("res") + 0.25, B("res")), (X("res") + 0.25, T("rev"))], color=ORANGE)
edge([(R("coord"), 1.72), (L("app"), 1.72)], "patient in, reasons out", (R("coord") + 0.06, 1.55), color=ORANGE, both=True)
edge([(X("rev"), B("rev")), (X("rev"), T("spot"))], color=ORANGE)

# serving band (built, on AWS)
section(-2.45, 0.55, "5. API, agent and MCP server (served on AWS)", "#fdf4e8", "#c7781a")
proc("fast", 2.75, -0.2, "9. FastAPI\nthe only writer", w=1.6, fill="#fbe6cc")
proc("agent", 4.8, -0.2, "10. LangGraph agent\nexplains, never decides", w=1.85, fill="#fbe6cc")
proc("mcp", 6.75, -0.2, "11. MCP server\n(read-only)", w=1.25, fill="#fbe6cc")
store("dec", 2.75, -1.1, "decisions\nadvance / exclude + who", w=1.6, h=0.5)
store("ledger", 4.8, -1.1, "ledger\nevery call + tokens", w=1.5, h=0.5)
store("dup", 6.75, -1.1, "rules, patients,\nmapping, tables", w=1.25, h=0.5)
ext("llm", 0.95, -1.95, "Claude Haiku 5.5\n(live on AWS)", w=1.4, h=0.5)
edge([(3.3, B("app")), (3.3, T("fast"))], "request in,\nexplanation out", (3.38, 0.75), color=ORANGE, both=True)
edge([(R("fast"), -0.2), (L("agent"), -0.2)], color=ORANGE, both=True)
edge([(R("agent"), -0.2), (L("mcp"), -0.2)], "tool calls", (5.72, 0.13), color=ORANGE, both=True)
edge([(X("dup"), T("dup")), (X("mcp"), B("mcp"))], "read-only", (X("dup") + 0.06, -0.62))
edge([(X("fast"), B("fast")), (X("fast"), T("dec"))])
edge([(L("mcp"), -0.35), (5.93, -0.35), (5.93, -1.1), (R("ledger"), -1.1)])
# the API reads the stores; the app reads nothing itself
edge([(X("dup"), B("dup")), (X("dup"), -2.3), (1.8, -2.3), (1.8, -0.12), (L("fast"), -0.12)],
     "the API reads rules, patients, mapping", (3.7, -2.3))
# live model calls
edge([(L("fast"), -0.33), (1.15, -0.33), (1.15, T("llm"))], "new trial, held\nfor review\n(300 calls/day)",
     (0.25, -0.95), color=ORANGE)
edge([(X("agent") - 0.85, B("agent")), (X("agent") - 0.85, Y("llm")), (R("llm"), Y("llm"))],
     "explanation, live", (2.15, -1.8), color=ORANGE)

# legend
ly = -2.7
ax.add_patch(Rectangle((0.3, ly - 0.13), 0.38, 0.26, fc="white", ec="#444444", lw=1))
ax.text(0.76, ly, "external entity", fontsize=7.5, va="center")
ax.add_patch(FancyBboxPatch((2.0, ly - 0.13), 0.38, 0.26, boxstyle="round,pad=0,rounding_size=0.07",
                            fc="#d7efe9", ec="#444444", lw=1))
ax.text(2.46, ly, "process (colour = stage)", fontsize=7.5, va="center")
ax.add_patch(Rectangle((3.75, ly - 0.09), 0.38, 0.18, fc="#f2f2f2", ec="none"))
ax.plot([3.75, 3.75], [ly - 0.09, ly + 0.09], color="#444444", lw=1)
ax.plot([4.13, 4.13], [ly - 0.09, ly + 0.09], color="#444444", lw=1)
ax.add_patch(Ellipse((3.94, ly - 0.09), 0.38, 0.07, fc="#f2f2f2", ec="#444444", lw=1))
ax.add_patch(Ellipse((3.94, ly + 0.09), 0.38, 0.07, fc="#f2f2f2", ec="#444444", lw=1))
ax.text(4.2, ly, "data store", fontsize=7.5, va="center")
ax.plot([5.0, 5.35], [ly, ly], color=ORANGE, lw=1.3)
ax.text(5.4, ly, "review / serving", fontsize=7.5, va="center")
fig.savefig(__file__.replace(".py", ".png"), dpi=220)