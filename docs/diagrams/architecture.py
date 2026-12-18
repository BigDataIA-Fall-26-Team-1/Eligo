"""Eligo architecture diagram for the README, proposal, Codelab, slides and video (diagrams library),
in the style of the course example: one layer per row, top to bottom, right-angle lines, bullet
details under each icon.

Draws docs/diagrams/architecture.png (needs Graphviz: brew install graphviz).
The system as delivered on 18 December 2026: every component is built; green lines are the data path,
orange lines the review and serving path.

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

try:
    from diagrams.onprem.workflow import Airflow as AirflowIcon
except ImportError:
    AirflowIcon = Python

try:
    from diagrams.onprem.ci import GithubActions as CIIcon
except ImportError:
    CIIcon = Rack

OUT = Path(__file__).resolve().parent / "architecture"
GRAPH = {"splines": "ortho", "nodesep": "0.9", "ranksep": "1.0", "pad": "0.4", "fontsize": "16", "newrank": "true",
         "ordering": "out"}
NODE = {"fontsize": "10"}


def box(fill, line):
    return {"bgcolor": fill, "pencolor": line, "fontsize": "13", "labeljust": "l", "rank": "same"}


def row(fill, line):
    """A layer whose contents sit on two levels (no rank=same on the outer box)."""
    return {"bgcolor": fill, "pencolor": line, "fontsize": "13", "labeljust": "l"}


def level():
    """A borderless box that keeps its icons side by side. The diagrams library names each box
    after its label, so every box in this file needs a different label."""
    return {"pencolor": "transparent", "bgcolor": "transparent", "rank": "same", "fontsize": "10"}


def flow(label=""):
    return Edge(color="#0B6E69", penwidth="1.6", xlabel=label, fontsize="9")


def review_flow(label=""):
    return Edge(color="#C77700", penwidth="1.6", xlabel=label, fontsize="9")


def serve(label="", **attrs):
    return Edge(color="#C77700", penwidth="1.6", xlabel=label, fontsize="9", **attrs)


with Diagram("Eligo architecture, as delivered (18 December 2026)", filename=str(OUT), outformat="png",
             show=False, direction="TB", graph_attr=GRAPH, node_attr=NODE):

    with Cluster("1. External Data Sources", graph_attr=box("#EEF4FB", "#9DB3D6")):
        ctgov = Internet("ClinicalTrials.gov API v2\n• every registered study\n• JSON, paged\n• stats endpoint")
        vocab = Storage("MeSH, SNOMED CT, UMLS\n• UMLS 2026AB slice\n• licensed, kept local")
        synthea = Rack("Synthea\n• 189 living synthetic\n  patients, fixed seeds")

    with Cluster("2. Data Pipeline  (DVC stages; Airflow DAG deployed on ECS Fargate)",
                 graph_attr=box("#EAF6F4", "#9CCFC9")):
        airflow = AirflowIcon("Airflow eligo_daily\n• one task per DVC stage\n• deployed, runs\n  the committed fixture")
        acquire = Python("acquire.py\n• page the API\n• retries, resume\n• SHA-256 manifest")
        reconcile = Python("reconcile.py\n• count vs 2 source counts\n• re-hash every file")
        flatten = Python("flatten.py\n• 5 Parquet tables\n• lossless line split\n• cleaning rules")
        audit = Python("audit_flatten.py\n• 25 DuckDB checks\n• cleaning log")

    with Cluster("3. Storage", graph_attr=box("#F4F4F4", "#BBBBBB")):
        s3 = S3("S3 (DVC remote)\n• raw snapshot, tables,\n  rules, patients")
        tables = SQL("Parquet + DuckDB\n• trials, criteria_lines,\n  conditions, mesh, sites")
        reports = Storage("reports/ (Git)\n• every measured result")
        chroma = Storage("Chroma (local)\n• candidate ontology codes\n  for each condition term")
        snowflake = SQL("Snowflake\n• one-time load,\n  5 of 5 tables reconcile\n• not read by the app")

    with Cluster("4. Rule Extraction and Matching",
                 graph_attr=row("#F3EEFA", "#C3AEDF")):
        with Cluster(" ", graph_attr=level()):
            sample = Python("sample.py, sample_wide.py\n• 30 type 2 diabetes trials\n• wide: 9,918 trials")
            extract = Python("extract.py\n• route lines in code\n• Claude Haiku 5.5, replayed\n• Pydantic contract,\n  quote check")
            match = Python("match.py\n• rules x patients\n• pass / fail / unknown")
        with Cluster("checks and human review", graph_attr=level()):
            crosscheck = Python("crosscheck.py\n• rules vs registry\n  age and sex fields")
            review = User("Human review\n• low-confidence rules\n• crosscheck disagreements\n• every condition mapping\n  (checked_by)")

    with Cluster("5. Application and Deployment  (AWS: ECS Fargate, ECR, Secrets Manager, CloudWatch, CloudFront)",
                 graph_attr=box("#FFF5E8", "#E8B98A")):
        ci = CIIcon("GitHub Actions\n• pytest on every PR\n• deploy to ECR and\n  ECS on merge")
        api = FastAPIIcon("FastAPI\n• POST /screen, why\n• POST /trials/{id}/extract\n• decisions (who, why)")
        agent = Python("LangGraph agent\n• explains results\n• never decides")
        mcp = Python("MCP server\n• six read-only tools")
        app = Python("Streamlit app, 6 pages\n• screen a patient\n• look up any trial\n• review queue")

    coordinator = User("Clinical research\ncoordinator")

    # built: data pipeline and storage
    ctgov >> flow("all studies") >> acquire
    acquire >> flow() >> reconcile
    reconcile >> flow() >> flatten
    flatten >> flow() >> audit
    acquire >> flow("dvc push") >> s3
    flatten >> flow() >> tables
    audit >> flow() >> reports

    # built: rule extraction and matching
    tables >> flow() >> sample
    sample >> flow("criteria lines") >> extract
    extract >> flow() >> crosscheck
    extract >> flow("rule lines") >> match
    extract >> review_flow("low confidence") >> review
    crosscheck >> review_flow("disagreements") >> review
    review >> Edge(color="#C77700", penwidth="1.6", xlabel="mapping sign-off", fontsize="9",
                   constraint="false") >> match
    synthea >> flow("living patients") >> match

    # keeps row 5 below the lower level of row 4 (draws nothing)
    review >> Edge(style="invis") >> app

    # application: the app reaches the data only through the API
    match >> flow("results + reasons") >> api
    api >> serve() >> app
    app >> serve() >> coordinator
    api >> serve("why") >> agent
    agent >> serve("tool calls") >> mcp
    mcp >> serve("read-only", constraint="false") >> tables
    ci >> Edge(color="#888888", penwidth="1.4", xlabel="deploy", fontsize="9") >> api

    # orchestration, ontology and the warehouse copy
    airflow >> flow("runs each stage") >> acquire
    vocab >> Edge(color="#6B3FA0", penwidth="1.4") >> chroma
    chroma >> Edge(color="#6B3FA0", penwidth="1.4", xlabel="candidate codes", fontsize="9",
                   constraint="false") >> review
    tables >> Edge(color="#888888", penwidth="1.4", xlabel="one-time load", fontsize="9") >> snowflake
