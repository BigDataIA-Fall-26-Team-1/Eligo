"""Eligo architecture diagram for the README (diagrams library), in the style of the course example:
one layer per row, top to bottom, right-angle lines, bullet details under each icon.

Draws docs/diagrams/architecture.png (needs Graphviz: brew install graphviz).
Solid = built today; dashed = planned for the final submission; dotted grey = stored in.

Usage (from the repo root):
    python docs/diagrams/architecture.py
"""

from pathlib import Path

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.storage import S3
from diagrams.generic.compute import Rack
from diagrams.generic.database import SQL
from diagrams.generic.storage import Storage
from diagrams.onprem.client import User
from diagrams.onprem.network import Internet
from diagrams.programming.language import Python

try:
    from diagrams.programming.framework import Fastapi as FastAPIIcon
except ImportError:
    FastAPIIcon = Python

OUT = Path(__file__).resolve().parent / "architecture"
GRAPH = {"splines": "ortho", "nodesep": "0.7", "ranksep": "1.0", "pad": "0.4", "fontsize": "16", "newrank": "true"}
NODE = {"fontsize": "10"}


def box(fill, line):
    return {"bgcolor": fill, "pencolor": line, "fontsize": "13", "labeljust": "l", "rank": "same"}


def flow(label=""):
    return Edge(color="#0B6E69", penwidth="1.6", xlabel=label, fontsize="9")


def planned(color="#E07B00"):
    return Edge(color=color, style="dashed")


def stored():
    return Edge(color="#888888", style="dotted")


with Diagram("Eligo architecture (solid = built today, dashed = planned)", filename=str(OUT), outformat="png",
             show=False, direction="TB", graph_attr=GRAPH, node_attr=NODE):

    with Cluster("1. External Data Sources", graph_attr=box("#EEF4FB", "#9DB3D6")):
        ctgov = Internet("ClinicalTrials.gov API v2\n• every registered study\n• JSON, paged")
        vocab = Storage("MeSH, SNOMED CT, UMLS\n(planned)\n• medical vocabularies")
        synthea = Rack("Synthea\n• synthetic patients\n• fixed seed")

    with Cluster("2. Data Pipeline  (dvc repro today; Airflow daily refresh planned)",
                 graph_attr=box("#EAF6F4", "#9CCFC9")):
        acquire = Python("acquire.py\n• page the API\n• retries, resume\n• SHA-256 manifest")
        reconcile = Python("reconcile.py\n• count vs 2 source counts\n• re-hash every file")
        flatten = Python("flatten.py\n• 5 Parquet tables\n• lossless line split\n• cleaning rules")
        audit = Python("audit_flatten.py\n• 25 DuckDB checks\n• cleaning log")

    with Cluster("3. Storage", graph_attr=box("#F4F4F4", "#BBBBBB")):
        s3 = S3("S3 (DVC remote)\n• raw snapshot, tables,\n  rules, patients")
        tables = SQL("Parquet + DuckDB\n• trials, criteria_lines,\n  conditions, mesh, sites")
        reports = Storage("reports/ (Git)\n• every measured result")

    with Cluster("4. Rule Extraction and Matching", graph_attr=box("#F3EEFA", "#C3AEDF")):
        review = User("Human review\n• uncertain rules\n• conflicts, mappings")
        extract = Python("extract.py\n• route lines in code\n• Claude Haiku 5.5\n• Pydantic contract")
        crosscheck = Python("crosscheck.py\n• rules vs registry\n  age and sex fields")
        match = Python("match.py\n• rules x patients\n• pass / fail / unknown")

    with Cluster("5. Application  (local today; AWS ECS Fargate planned)", graph_attr=box("#FFF5E8", "#E8B98A")):
        app = Python("Streamlit app\n• screen a patient live\n• why for every result")
        api = FastAPIIcon("FastAPI (planned)\n• POST /screen\n• GET /why")
        agent = Python("LangGraph agent (planned)\n• explains results\n• never decides")
        mcp = Python("MCP server (planned)\n• read-only tools")

    coordinator = User("Clinical research\ncoordinator")

    # data flow
    ctgov >> flow("all studies") >> acquire
    acquire >> flow() >> reconcile
    reconcile >> flow() >> flatten
    flatten >> flow() >> audit
    acquire >> stored() >> s3
    flatten >> flow() >> tables
    audit >> stored() >> reports
    tables >> flow("criteria lines") >> extract
    extract >> flow() >> crosscheck
    crosscheck >> flow() >> match
    extract >> Edge(color="#C77700", style="dashed") >> review
    synthea >> flow("patients") >> match
    vocab >> planned("#6B3FA0") >> extract
    match >> flow("results + reasons") >> app
    app >> flow() >> coordinator
    app >> planned() >> api
    api >> planned() >> agent
    agent >> planned() >> mcp
