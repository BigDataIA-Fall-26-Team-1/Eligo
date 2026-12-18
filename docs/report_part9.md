# Part 9: cloud deployment and CI/CD (draft for the team to rewrite)

Draft written from the repository on 18 December 2026. Every number is labelled:
- measured, with the file or run it comes from;
- estimate;
- setting, a value in a repo file.

The full technical reference is `docs/deployment.md`; this section is the summary for the report.

## 1. What Part 9 had to deliver

Run Eligo on AWS behind a public HTTPS address, keep the data and the recorded agent answers together in the
images, deploy automatically when `main` changes, run the pipeline on a schedule with Airflow, keep secrets out of
the repo and the images, record the ledgers somewhere that survives a restart, and report what it costs.

## 2. Architecture: 4 containers, 2 workflows, AWS services

**Four containers in two ECS Fargate services** (region us-east-2, every resource tagged `Project=eligo`):

| Service | Containers | Size (setting) | Public address |
|---|---|---|---|
| `eligo` | `app` (Streamlit, port 8501), `api` (FastAPI, 8000), `mcp` (MCP server, 8765) | 1 vCPU, 4 GB (`deploy/ecs-taskdef.json`) | https://d120v1g3ieyprh.cloudfront.net |
| `eligo-airflow` | `airflow` (Airflow 3.4.0, UI on 8080) | 1 vCPU, 3 GB (`deploy/ecs-taskdef-airflow.json`) | https://d322e0pu7zufwh.cloudfront.net/ |

The public address serves only the Streamlit app; the API and the MCP server run in the same Fargate task and are
reachable only from it. The app calls the API at `http://localhost:8000`, because the containers of one task share
one network address.

**Two GitHub Actions workflows:**

| Workflow | When | What |
|---|---|---|
| `ci.yml` | every pull request and every push to `main` | tests on the committed fixture; builds the `ci` stage of the app, API and MCP images |
| `deploy.yml` | push to `main` that changes what the images are built from | `dvc pull`, builds the three `full` images, pushes to ECR, registers a task definition revision, updates service `eligo` |

**AWS services used:** ECS on Fargate (2 services, 1 cluster), ECR (4 repositories), an application load balancer
(listeners 80 and 8080), CloudFront (2 distributions, HTTPS), Secrets Manager (`eligo/airflow-password`, `eligo/anthropic-api-key`),
CloudWatch Logs (4 log groups, 7 days), IAM (task execution role, GitHub deploy role, OIDC provider), S3 (the DVC
remote, from Part 0), the default VPC with three public subnets, and Cost Explorer for the measured cost.

## 3. Why this design

- **Fargate, not EC2 or Kubernetes:** containers run without managing servers; one task per service is enough for a
  course demo with synthetic patients.
- **App, API and MCP in one task:** they share one network address, so the API and the MCP server need no public
  port; only the app is exposed.
- **Airflow as its own service:** Deploy updates only service `eligo`, so a merge never restarts Airflow, and a busy
  scheduler cannot slow the app. Considered and not used: MWAA (managed Airflow) and one EC2 instance.
- **Data baked into the images:** the agent's recorded answers are keyed on the matching output and the criteria
  text (`handoff_part7.md` section 6), so data and cache must come from the same commit; building all three images
  from one commit keeps them together.
- **CloudFront in front of the load balancer:** HTTPS with CloudFront's certificate and no domain to buy; the load
  balancer accepts traffic only from CloudFront's address list.

## 4. Images

- What is inside: code, settings, `data/flat` and `data/rules` for snapshot `20261201T0531Z`, `data/patients/csv`
  (measured: 310,864,653 bytes, 18 files, 189 living patients, `reports/patient_expansion.json`) and
  `outputs/cache_agent/` (62 files, prompt v4). Never inside: `data/raw`, `data/vocab`, `.env`, any API key;
  `tests/test_dockerignore.py` checks the allowlist.
- Measured sizes in ECR: app 189,211,189 bytes, API 1,328,747,449 bytes, MCP 1,308,975,653 bytes (tag `103f0d0`);
  Airflow 1,084,635,309 bytes (tag `def0f8e`).
- Measured memory in the local Compose run (`docker stats`): about 1,625 MiB for the three containers, which is why
  the task has 4 GB; Airflow 1.123 GiB locally, so 3 GB.

## 5. Deploy on merge

- GitHub signs each run with a short-lived token; AWS lets the run take the role `eligo-github-deploy` only if the
  token comes from `main` of this repository (OIDC). No AWS key is stored in GitHub. The role can push only to
  `eligo-*` repositories, read only the DVC bucket and update only service `eligo` (`deploy/github-deploy-policy.json`).
- A paths filter (#168) means only merges that change what the images are built from deploy; documentation merges
  do not.
- Deploy runs alongside CI, not after it: a `workflow_run` trigger would ignore the paths filter. Every pull request
  runs CI before it is merged.
- Rehearsed on 17 December 2026 with the merge of #165 (`103f0d0`, #85). Measured: 14 Deploy runs on `main` by
  18 December, all green; run 12 was cancelled because a newer merge replaced it while it waited. Durations on the
  GitHub run pages: 11 min 46 s and 23 min 47 s.

## 6. Airflow on AWS

- `dags/eligo_daily.py` turns the 15 `dvc.yaml` stages into 15 tasks in the same order, daily at 00:00 UTC
  (setting). On AWS it runs the committed fixture only (`ELIGO_DATA_MODES=fixture`); the four stages that need the
  real snapshot are skipped.
- Measured (`reports/airflow_deploy_runs.txt`): two scheduled runs on AWS, both success, each with 11 tasks success
  and 4 skipped.
- It shows the pipeline running on a schedule; it does not refresh the data the app shows. Its image is built by
  hand, not by Deploy.

## 7. Ledgers, logs and secrets

- A Fargate container loses its disk when it stops. `docker/entrypoint.sh` copies each new row of the MCP, agent
  and decision ledgers to the container's output, which ECS sends to CloudWatch Logs.
- Measured smoke test (`reports/deploy_smoke_ledger.txt`): one "Ask why" in the deployed app gave 4 `[mcp_ledger]`
  rows and 1 `[agent_ledger]` row whose call ids match.
- The Airflow admin password and the Anthropic API key are Secrets Manager secrets, read by the task execution role
  at start-up; the repo and the images hold no password, no key and no account number (templates use placeholders
  filled in a temporary copy).

## 8. Cost

- Measured (`reports/aws_cost_measured.md`, Cost Explorer, estimated by AWS): 3.9872 USD of usage from 1 to
  17 December 2026 before credits, all covered by credits (0.00 USD charged). 17 December, when the deployment
  started, is most likely incomplete.
- Estimate from the AWS price list (`docs/deployment.md` section 10): about 19 USD per week for the app alone and
  about 30 USD with an Airflow task of the same size.

## 9. Problems met and how they were fixed

| Problem | Cause | Fix |
|---|---|---|
| First Deploy run failed at the AWS login | GitHub's token subject includes the owner and repository ids, not only the names | trust policy accepts both forms (#166) |
| `docker login` to ECR failed on Windows | Windows Credential Manager cannot hold the long ECR token | a temporary Docker settings folder without the credential helper |
| `eligo-airflow:1` did not start | a secret given by name is read as an SSM parameter | the secret's full ARN, filled at register time (revision 2) |
| Fixture DAG run would fail at `extract_chia` | only `--scope wide` stages were skipped on the fixture | every non-sample scope skipped (`3b0c24d`, #157) |

## 10. Limits and what is not done

- One task per service, no autoscaling; the app has no login (synthetic patients only).
- HTTP between CloudFront and the load balancer is inside AWS but not encrypted.
- The deployed agent runs live since #184 (Deploy run 17): `ELIGO_AGENT_MODE=record`, key from
  `eligo/anthropic-api-key` with a monthly spend limit (`docs/deployment.md` section 4). Recorded questions replay
  from the cache; any other question calls the paid API, and the app has no login.
- Airflow keeps its run history in SQLite inside the container, so it resets when the task restarts.
- Tear-down after grading follows the order in `docs/deployment.md` section 12.
