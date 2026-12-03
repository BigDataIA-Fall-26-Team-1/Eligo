"""Eligo final-project architecture diagram for the README.

Draws docs/diagrams/architecture.png with the `diagrams` library (needs Graphviz installed).
Solid arrows and "(built)" labels run today; dashed arrows and "(planned)" labels are the
18 December design. Keep it in step with dvc.yaml and the README: built means it is in the repo.

Optional logos: put a PNG named after the key below (for example streamlit.png) in
docs/diagrams/icons/ and it replaces the generic icon for that box.

Usage (from the repo root):
    python docs/diagrams/architecture.py
"""

from pathlib import Path

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import ECR, Fargate
from diagrams.aws.management import Cloudwatch
from diagrams.aws.security import SecretsManager
from diagrams.aws.storage import S3
from diagrams.custom import Custom
from diagrams.generic.compute import Rack
from diagrams.generic.database import SQL
from diagrams.generic.storage import Storage
from diagrams.onprem.ci import GithubActions
from diagrams.onprem.client import User
from diagrams.onprem.network import Internet
from diagrams.onprem.workflow import Airflow
from diagrams.programming.language import Python
from diagrams.saas.analytics import Snowflake

try:
    from diagrams.programming.framework import Fastapi as FastAPIIcon
except ImportError:
    FastAPIIcon = Python

HERE = Path(__file__).resolve().parent
OUT = HERE / "architecture"
ICONS = HERE / "icons"


def icon(key, label, fallback):
    """Use docs/diagrams/icons/<key>.png if present, else the library's generic icon."""
    path = ICONS / f"{key}.png"
    return Custom(label, str(path)) if path.exists() else fallback(label)


def cluster_style(bg, border):
    return {"bgcolor": bg, "pencolor": border, "penwidth": "2", "fontsize": "15", "fontname": "Helvetica-Bold",
            "margin": "18", "labeljust": "l"}


TEAL, PURPLE, ORANGE, GREY = "#0B6E69", "#6B3FA0", "#E07B00", "#7A7A7A"


def built(color, label=""):
    return Edge(color=color, penwidth="2.2", label=label, fontsize="11", fontcolor=color)


def planned(color, label=""):
    return Edge(color=color, penwidth="1.6", style="dashed", label=label, fontsize="11", fontcolor=color)


GRAPH = {"fontsize": "22", "fontname": "Helvetica-Bold", "pad": "0.6", "nodesep": "0.7", "ranksep": "1.0",
         "splines": "spline", "labelloc": "t"}

with Diagram("Eligo: final architecture  (solid = built today, dashed = planned for 18 December)",
             filename=str(OUT), outformat="png", show=False, direction="LR", graph_attr=GRAPH):

    with Cluster("Sources", graph_attr=cluster_style("#EEF4FB", "#4A78B5")):
        ctgov = Internet("ClinicalTrials.gov API v2\n(built)")
        synthea = Rack("Synthea patients\n(built)")
        ontology = Storage("MeSH, SNOMED CT, UMLS\n(planned)")

    with Cluster("Data engineering (DVC pipeline)", graph_attr=cluster_style("#EAF6F4", TEAL)):
        airflow = Airflow("Airflow daily refresh\n(planned)")
        ingest = icon("python", "acquire + reconcile\n(built)", Python)
        transform = icon("python", "flatten + audit\n(built)", Python)
        tables = icon("duckdb", "Parquet + DuckDB\n(built)", SQL)
        snowflake = Snowflake("Snowflake\n(planned, if access)")

    with Cluster("Intelligence", graph_attr=cluster_style("#F3EEFA", PURPLE)):
        llm = icon("anthropic", "Claude Haiku 5.5\nPydantic contract\nreplay cache (built)", Rack)
        extract = icon("python", "extract rules + crosscheck\n(built)", Python)
        vectors = icon("chroma", "Chroma candidate codes\n(planned)", Storage)
        match = icon("python", "match: pass / fail / unknown\n(built)", Python)

    with Cluster("AWS us-east-2", graph_attr=cluster_style("#FFF5E8", ORANGE)):
        s3 = S3("S3: DVC remote\n(built)")
        with Cluster("ECS Fargate (planned)", graph_attr=cluster_style("#FFFFFF", ORANGE)):
            mcp = icon("mcp", "MCP server\nread-only tools", Python)
            agent = icon("langgraph", "LangGraph agent\nexplains, never decides", Python)
            api = icon("fastapi", "FastAPI", FastAPIIcon)
            app = icon("streamlit", "Streamlit app\n(built locally)", Python)
        ecr = ECR("ECR images\n(planned)")
        secrets = SecretsManager("Secrets Manager\n(planned)")
        logs = Cloudwatch("CloudWatch logs\n(planned)")

    ci = GithubActions("GitHub Actions\nCI (built)")
    coordinator = User("Clinical research\ncoordinator")

    # main flow (built)
    ctgov >> built(TEAL, "all studies") >> ingest >> built(TEAL, "raw JSON") >> transform
    transform >> built(TEAL, "5 tables") >> tables >> built(PURPLE, "criteria lines") >> extract
    llm >> built(PURPLE) >> extract
    extract >> built(PURPLE, "validated rules") >> match
    synthea >> built(TEAL, "patients") >> match
    match >> built(ORANGE, "results + reasons") >> app
    app >> built(ORANGE) >> coordinator
    transform >> Edge(color=GREY, style="dotted", label="versioned", fontsize="11") >> s3
    ci >> Edge(color=GREY, style="dotted", label="every PR", fontsize="11") >> ingest

    # planned
    airflow >> planned(TEAL, "schedule") >> ingest
    tables >> planned(TEAL) >> snowflake
    ontology >> planned(PURPLE) >> vectors >> planned(PURPLE, "codes") >> extract
    match >> planned(ORANGE) >> mcp >> planned(ORANGE) >> agent >> planned(ORANGE) >> api >> planned(ORANGE) >> app
    ci >> planned(GREY, "deploy") >> ecr
    secrets >> planned(GREY) >> api
    api >> planned(GREY) >> logs
