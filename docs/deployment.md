# Eligo deployment (Part 9): AWS, Docker and deploy on merge

This page describes how Eligo runs on AWS, how a merge to `main` reaches it, what it costs, how to roll back and how
to tear it down. Every number names its source. "Built" means running or merged on 18 December 2026; "planned" means
not built yet.

| Address | What |
|---|---|
| https://d120v1g3ieyprh.cloudfront.net | Eligo app (Streamlit), no login |
| https://d322e0pu7zufwh.cloudfront.net/ | Airflow UI for `eligo_daily`, user `admin`, password in Secrets Manager (`eligo/airflow-password`) |

Region: us-east-2, United States (Ohio). Every resource is tagged `Project=eligo`.

## 1. Status

| Piece | Status (18 December 2026) |
|---|---|
| Docker images for app, API and MCP server; Compose for a laptop | Built (#81, PR #161) |
| One ECS Fargate task with the three containers, behind a load balancer and CloudFront (HTTPS) | Built (service `eligo`) |
| Ledger rows on AWS (CloudWatch Logs) and a smoke test | Built (`reports/deploy_smoke_ledger.txt`) |
| Deploy on merge to `main` through OIDC (`.github/workflows/deploy.yml`) | Built; 14 runs on `main`: all green, one cancelled as superseded (section 7); the first run passed on a re-run after a trust fix (section 7.1) |
| Airflow `eligo_daily` as its own ECS service behind CloudFront | Built (PR #172); two scheduled runs recorded (`reports/airflow_deploy_runs.txt`) |
| Live agent mode with an Anthropic key in Secrets Manager | Built on branch `part-9-agent-live` (section 4): the API runs in record mode with `ANTHROPIC_API_KEY` from `eligo/anthropic-api-key`; live after the merge deploys, once the repository variable `ANTHROPIC_SECRET_ARN` is set |
| Snowflake login in Secrets Manager | Not needed: nothing deployed reads Snowflake; the load is a one-time run (#58, `reports/snowflake_load.json`) and the API reading Snowflake was dropped (#59) |
| Measured cost from the AWS bill | Recorded for 1 to 17 December (section 10, `reports/aws_cost_measured.md`); covered by credits |

## 2. How a request flows

**App.**

1. The browser opens `https://d120v1g3ieyprh.cloudfront.net`. CloudFront ends HTTPS (its default certificate) and
   forwards every request with caching disabled (`deploy/cloudfront-distribution.json`).
2. CloudFront sends the request over HTTP port 80 to the load balancer `eligo-alb`. The security group
   `eligo-alb-sg` accepts port 80 only from CloudFront's address list (`pl-b6a144df`), so the load balancer cannot be
   reached directly from the internet.
3. The load balancer forwards to the task's Streamlit app on port 8501 (target group `eligo-app-tg`, health check
   `/_stcore/health`). The task's security group accepts port 8501 only from `eligo-alb-sg`.
4. The app calls the API at `http://localhost:8000` (`ELIGO_API_URL` in `deploy/ecs-taskdef.json`). The containers
   of one Fargate task share one network address, so `localhost` reaches the API container.
5. The API screens with the deterministic matching code. "Ask" runs the Part 7 agent inside the API container, which
   calls the Part 6 tools in the same process. It runs live (`ELIGO_AGENT_MODE=record`): a recorded answer is
   replayed from the cache, and any other question calls the Anthropic API with the key from Secrets Manager.

The public address serves only the Streamlit app; the API and the MCP server run in the same Fargate task and are
reachable only from it. No security group rule opens port 8000 or 8765. Because Streamlit answers every path with its
page, `/health` through CloudFront shows the Streamlit page: the app's public health check is `/_stcore/health`, and
the API's `/health` is the container health check ECS runs inside the task. The MCP container runs the Part 6 server
over HTTP on port 8765 inside the task.

**Airflow.** The browser opens `https://d322e0pu7zufwh.cloudfront.net/`; CloudFront sends it to port 8080 of the same
load balancer (`deploy/cloudfront-airflow.json`); the listener on 8080 forwards to target group `eligo-airflow-tg`,
which holds the Airflow task of service `eligo-airflow`. Port 8080 on the load balancer is open only to CloudFront
(security group `eligo-alb-airflow-sg`), and the task accepts 8080 only from the load balancer.

Airflow and the app do not talk to each other. The app reads the data baked into its images by Deploy; Airflow runs
the pipeline on the committed fixture inside its own container (section 5).

Traffic between CloudFront and the load balancer is HTTP inside AWS; only the browser-to-CloudFront part is HTTPS.

## 3. What runs on AWS

| Resource | Name | Notes |
|---|---|---|
| Network | default VPC, three public subnets (2a, 2b, 2c) | tasks get a public IP so they can pull images from ECR without a NAT gateway |
| Image registry (ECR) | `eligo-app`, `eligo-api`, `eligo-mcp`, `eligo-airflow` | scan on push; keep the last 3 images per repository (`deploy/ecr-lifecycle.json`) |
| Task execution role | `eligo-ecs-task-execution` | AWS managed `AmazonECSTaskExecutionRolePolicy` (pull images, write logs) plus `deploy/ecs-execution-secrets-policy.json` (read secrets named `eligo/*`) |
| Secrets Manager | `eligo/airflow-password`, `eligo/anthropic-api-key` | read by the execution role at task start; passed to Airflow as `ELIGO_AIRFLOW_PASSWORD` and to the API as `ANTHROPIC_API_KEY` |
| Logs (CloudWatch) | `/ecs/eligo-app`, `/ecs/eligo-api`, `/ecs/eligo-mcp`, `/ecs/eligo-airflow` | 7-day retention |
| Security groups | `eligo-alb-sg` (80 from CloudFront), `eligo-alb-airflow-sg` (8080 from CloudFront), `eligo-task-sg` (8501 and 8080 from `eligo-alb-sg` only) | the 8080 rule has its own group so the CloudFront address list is not added twice to one group |
| ECS cluster | `eligo` | |
| ECS service `eligo` | 1 Fargate task, family `eligo` (`deploy/ecs-taskdef.json`) | updated by Deploy; health-check grace 180 s; circuit breaker with automatic rollback |
| ECS service `eligo-airflow` | 1 Fargate task, family `eligo-airflow` (`deploy/ecs-taskdef-airflow.json`), revision `eligo-airflow:2` | updated by hand; health-check grace 180 s; circuit breaker with automatic rollback |
| Load balancer | `eligo-alb`; listener 80 to `eligo-app-tg`, listener 8080 to `eligo-airflow-tg` | internet-facing, reachable only from CloudFront |
| CDN | CloudFront `E1HHAJFM8J829R` (app), `E37KI4YYIZMQPT` (Airflow) | PriceClass_100, HTTP to HTTPS redirect, caching disabled |
| GitHub access | OIDC provider `token.actions.githubusercontent.com`, role `eligo-github-deploy` | section 6 |

The AWS account number is not written in any repo file. The templates hold placeholders that are filled into a
temporary copy when they are used: `ACCOUNT_ID` and `IMAGE_TAG` (both task definitions), `ANTHROPIC_SECRET_ARN`
(app task definition, filled by Deploy from the repository variable of the same name), `AIRFLOW_SECRET_ARN`
(Airflow task definition), `ALB_DNS` and `CALLER_REF` (both CloudFront files).

## 4. The app task: three containers in one Fargate task

| Container | Image | Port | Essential | Health check | Notes |
|---|---|---|---|---|---|
| `api` | `eligo-api` | 8000 | yes | `GET /health` | `ELIGO_AGENT_MODE=record` with `ANTHROPIC_API_KEY` from `eligo/anthropic-api-key`; runs the agent and its MCP tools in process |
| `mcp` | `eligo-mcp` | 8765 | no | TCP connect to 8765 | Part 6 server over HTTP; if it stops, the task keeps running |
| `app` | `eligo-app` | 8501 | yes | `GET /_stcore/health` | starts only after `api` reports HEALTHY |

**Live agent mode.** The `api` container runs with `ELIGO_AGENT_MODE=record` (`src/eligo/api.py`: record is the live
mode, calling the Anthropic API on a cache miss) and gets `ANTHROPIC_API_KEY` from the Secrets Manager secret
`eligo/anthropic-api-key` (workspace "eligo-deploy", $20 monthly limit as set by Preksha), read by the execution role
at task start. `deploy/ecs-taskdef.json` holds the placeholder `ANTHROPIC_SECRET_ARN`; Deploy fills it from the
repository variable of the same name and stops before building if that variable is not the secret's full ARN.
Record mode also lets "Look up any trial" (`POST /trials/{nct_id}/extract`) make live LLM calls, up to 300 per UTC
day (`params.yaml` `api.extract_calls_per_day`); the count is kept inside the container, so it starts again when the
task restarts. Agent questions have no daily cap of their own: the workspace limit is the cap. Local runs and CI stay
in replay with no key. After grading: revoke the key, delete the secret and set the mode back to `replay`.

Task size: 1 vCPU and 4 GB. Measured memory after requests in the local Compose run (`docker stats`): app 52.14 MiB,
API 626.7 MiB, MCP 946.5 MiB, about 1,625 MiB in total. 4 GB (4,096 MiB) leaves about 2,470 MiB of headroom.

What is inside the images (the `full` stage of each Dockerfile, and `.dockerignore`, which lets in only these paths):

- Code and settings: `src/`, `app/` (app image only), `params.yaml`, `prompts/`, `mappings/`.
- Data, from DVC: `data/flat/20261201T0531Z/`, `data/rules/20261201T0531Z/`, `data/patients/csv/` (310,864,653 bytes,
  18 files; 189 living patients, `reports/patient_expansion.json`).
- The agent's recorded answers: `outputs/cache_agent/` (62 files, prompt v4).
- Small report files the API reads (`reports/manifest.json`, `reports/coverage.csv` and the evidence files).

Never inside an image: `data/raw`, `data/vocab` (licensed UMLS files), `.env` or any API key. `tests/test_dockerignore.py`
checks `.dockerignore`.

Image sizes in ECR for tag `103f0d0` (`aws ecr describe-images`): app 189,211,189 bytes, API 1,328,747,449 bytes,
MCP 1,308,975,653 bytes.

The data and the recorded answers must come from the same commit: the agent's cache keys include the matching output
and the criteria text, so different data makes every recorded question miss (`handoff_part7.md` section 6). Building
all three images from one commit keeps them together.

## 5. Airflow on AWS

**What it does.** `dags/eligo_daily.py` turns each of the 15 `dvc.yaml` stages into one task, in the same order, and
runs them daily at 00:00 UTC (`0 0 * * *`). A failing task stops every later task. On AWS it runs the committed
fixture only (`ELIGO_DATA_MODES=fixture` in `docker/airflow.Dockerfile`): the four stages that need the real snapshot
(`extract_wide`, `extract_chia`, `crosscheck_wide`, `match_wide`) refuse the fixture and are skipped. It shows the
pipeline running on a schedule; it does not refresh the data the app shows.

**Image.** `eligo-airflow:def0f8e`, built from a fresh clone of `main` at `def0f8e` with `docker/airflow.Dockerfile`
and its own allowlist `docker/airflow.Dockerfile.dockerignore` (build context 1.67 MB). In ECR: 1,084,635,309 bytes.
Local test before the push: healthy after about 20 s, DAG `eligo_daily` with 15 tasks, 0 import errors, 1.123 GiB of
memory (`docker stats`), close to the peak of about 1.04 GB in PR #157.

**Task.** 1 vCPU and 3 GB (`deploy/ecs-taskdef-airflow.json`), one essential container `airflow` on port 8080, health
check `GET /api/v2/monitor/health` every 30 s after a 120 s start period. The admin password comes from
`eligo/airflow-password`; the image holds no password (`docker/airflow_start.py` writes it at start-up and stops the
container if the variable is missing).

**Evidence** (`reports/airflow_deploy_runs.txt`, read from the deployed Airflow API through CloudFront on 18 December
2026 at 00:11 UTC): run `scheduled__2026-12-17T00:00:00+00:00` (23:53:20 to 23:53:56 UTC) and run
`scheduled__2026-12-18T00:00:00+00:00` (00:00:01 to 00:00:16 UTC), both `success`, each with 11 tasks success and
4 skipped.

**Lesson.** `eligo-airflow:1` did not start: its `valueFrom` held the secret's name, and ECS reads a bare name as an
SSM Parameter Store parameter, which the execution role may not read (`ssm:GetParameters` denied). A Secrets Manager
secret must be given by its ARN; revision 2 fills `AIRFLOW_SECRET_ARN` with it at register time.

**Updating Airflow by hand** (it is not part of Deploy): build `eligo-airflow:<commit>` from a fresh clone, push it to
ECR (section 8), fill `ACCOUNT_ID`, `IMAGE_TAG` and `AIRFLOW_SECRET_ARN` into a temporary copy of
`deploy/ecs-taskdef-airflow.json`, register it, then
`aws ecs update-service --cluster eligo --service eligo-airflow --task-definition eligo-airflow:<revision>`.

**Limits.** Airflow standalone keeps its run history in SQLite inside the container, so the history resets when the
task restarts. Run history and logs in the UI are the evidence while the task runs; `reports/airflow_deploy_runs.txt`
keeps the record.

## 6. Ledgers and logs on AWS

A Fargate container loses its disk when it stops, so the ledger files in `outputs/ledger/` would be lost.
`docker/entrypoint.sh` (the start script of the API and MCP images) follows `mcp_ledger.jsonl`, `agent_ledger.jsonl`
and `decisions.jsonl` and copies each new row to the container's output with its ledger's name in front, for example
`[mcp_ledger] {"call_id": ...}`. ECS sends container output to CloudWatch Logs. The Python code is unchanged and still
writes the files as on a laptop.

Smoke test (`reports/deploy_smoke_ledger.txt`, read from `/ecs/eligo-api` on 17 December 2026, images `bba60fc`): in
the deployed app, demo pair `75d6a35c` with NCT07083336, "Ask why" gave one `GET /screen/.../why` with status 200,
4 `[mcp_ledger]` rows (one per tool call, caller `eligo-agent`) and 1 `[agent_ledger]` row (`node explain`,
`from_cache true`) whose `mcp_call_ids` match the 4 MCP rows. Screening alone (`POST /screen`) writes no MCP rows,
because it calls the matching code directly.

Logs are kept 7 days, so the evidence is copied into `reports/deploy_smoke_ledger.txt`.

## 7. CI and deploy on merge

| Workflow | Runs on | What it does |
|---|---|---|
| `ci.yml` | every pull request and every push to `main` | tests on the committed fixture; builds the `ci` stage of the app, API and MCP Dockerfiles (packages and code, no data) |
| `deploy.yml` | push to `main` that changes a file the images are built from, or by hand | builds the three `full` images with the data, pushes them, registers a task definition revision and updates service `eligo` |

Deploy runs alongside CI on `main`; it does not wait for CI to pass. A pull request runs CI before it is merged, and
the merge then starts both workflows. Deploy is not started by CI on purpose: a `workflow_run` trigger would ignore
Deploy's `paths` filter (#168), so every merge, including documentation-only merges, would rebuild and redeploy.

The `paths` filter lists what the Dockerfiles copy (`src/`, `app/`, `docker/`, `prompts/`, `mappings/`,
`outputs/cache_agent/`, `params.yaml`, `requirements.txt`, `.dockerignore`, the report files the API reads), plus
`dvc.lock`, `data/*.dvc`, `deploy/` and `deploy.yml` itself. If a Dockerfile starts copying a new path, that path must
be added to the filter.

Deploy steps (`.github/workflows/deploy.yml`):

1. Free disk space on the runner.
2. Get temporary AWS credentials through OIDC (section 7.1).
3. `dvc pull data/patients data/flat data/rules` from the S3 remote (read only), with DVC pinned to 3.67.1.
4. Build the `full` stage of the app, API and MCP images, tag each with the short commit, push to ECR.
5. Fill `deploy/ecs-taskdef.json` with the account and tag, register a new revision, update service `eligo`.
6. Wait until the service is stable and print its state.

Only one deploy runs at a time (`concurrency: deploy`, `cancel-in-progress: false`): a running deploy is never
stopped, and when several merges arrive while one runs, GitHub keeps only the newest waiting run. That is why run 12
(the merge of #174) shows as cancelled; run 13 deployed the newer `main`. The job is skipped, not failed, when the
repository variable `AWS_DEPLOY_ROLE_ARN` is not set. Durations seen on the GitHub run pages: 11 min 46 s (run 6,
`c52a749`) and 23 min 47 s (run 7, `2122f6e`).

Deploy updates only service `eligo`. Airflow is not in `deploy.yml`; its image is built by hand (section 5).

### 7.1 AWS access without stored keys (OIDC)

GitHub gives each run a short-lived signed token. AWS trusts GitHub's token issuer (the OIDC provider) and lets a run
take the role `eligo-github-deploy` only if the token says it comes from `main` of this repository
(`deploy/github-deploy-trust.json`). Sessions last up to 2 hours. No AWS key is stored in GitHub; the role's address
is the repository variable `AWS_DEPLOY_ROLE_ARN`.

The role can only do what Deploy needs (`deploy/github-deploy-policy.json`): log in to ECR and push to `eligo-*`
repositories; read the DVC bucket `eligo-dvc`; register task definitions; update only the service `eligo/eligo`; pass
only the role `eligo-ecs-task-execution` to ECS.

Lesson from the first run: run `50143202075` (the merge of #165, `103f0d0`) failed at the OIDC step with "Not
authorized to perform sts:AssumeRoleWithWebIdentity". CloudTrail showed that GitHub's token subject for this
repository includes the owner and repository ids
(`repo:BigDataIA-Fall-26-Team-1@<owner id>/Eligo@<repo id>:ref:refs/heads/main`), not only the names. The trust
policy now accepts both forms (#166); the re-run was green.

### 7.2 Rehearsed deploy

On 17 December 2026 the merge of #165 (`103f0d0`) was the rehearsal of a clean deploy from `main` (#85). After the
trust fix, the re-run pushed images tagged `103f0d0` and moved the service from `eligo:1` (deployed by hand) to
`eligo:2`, and the app answered `ok` through CloudFront. Every later qualifying merge deployed with no manual step;
on 17 December, before the merges of #157 and later, the service ran `eligo:8` with images `2122f6e`, and
`https://d120v1g3ieyprh.cloudfront.net/_stcore/health` returned 200 `ok`. Each green run registers a new revision,
so read the current one with
`aws ecs describe-services --cluster eligo --services eligo --query "services[0].taskDefinition"`.

## 8. Deploy by hand (first set-up, or when GitHub Actions is unavailable)

`eligo:1` was deployed this way from a Windows laptop. The order follows `deploy.yml`:

1. `dvc pull data/patients data/flat data/rules`.
2. `docker build -f docker/<name>.Dockerfile --target full -t <registry>/eligo-<name>:<tag> .` for app, API and MCP.
3. Log in to ECR (`aws ecr get-login-password | docker login --username AWS --password-stdin <registry>`) and push.
4. Fill `ACCOUNT_ID` and `IMAGE_TAG` into a temporary copy of `deploy/ecs-taskdef.json`, then
   `aws ecs register-task-definition --cli-input-json file://<copy>`, then delete the copy.
5. `aws ecs update-service --cluster eligo --service eligo --task-definition eligo:<revision>`.

Windows notes:

- `docker login` to ECR fails with "The stub received bad data": Windows Credential Manager cannot hold the long ECR
  token. Fix: copy `%USERPROFILE%\.docker` to a temporary folder, remove `credsStore` and `credHelpers` from its
  `config.json`, add an empty `auths` entry for the registry, point `DOCKER_CONFIG` at that folder, log in and push,
  then remove the variable and delete the folder.
- Windows PowerShell 5.1 drops empty `""` arguments and breaks strings with `"` when passing them to `aws` or `gh`;
  write such text to a file and pass the file. JSON for `aws` is written as ASCII (no byte order mark).
- Docker Desktop pushes an image index (a small list pointing at the image for each platform); `describe-images`
  showed no scan status for the `eligo-airflow:def0f8e` tag.

## 9. Rollback

- Automatic: each service's deployment circuit breaker rolls it back to the last working revision if the new tasks do
  not become healthy.
- By hand: `aws ecs update-service --cluster eligo --service eligo --task-definition eligo:<earlier revision>` (or
  `--service eligo-airflow --task-definition eligo-airflow:<earlier revision>`). ECR keeps only the last 3 images per
  repository (`deploy/ecr-lifecycle.json`), so only a revision whose image tag still exists can start. Check first
  with `aws ecr describe-images --repository-name eligo-api --query "imageDetails[].imageTags"`. Older revisions such
  as `eligo:1` (tag `bba60fc`) point to images that have likely been expired.

## 10. Cost

Prices (AWS Price List API, run 2026-12-17 15:46 UTC, on-demand, us-east-2):

| Item | Price (USD) |
|---|---|
| Fargate | 0.04048 per vCPU-hour; 0.004445 per GB-hour; ephemeral storage 0.000111 per GB-hour |
| Application load balancer | 0.0225 per hour plus 0.008 per LCU-hour |
| Public IPv4 address | 0.005 per hour |
| ECR storage | 0.10 per GB-month |
| CloudWatch Logs | 0.50 per GB ingested; 0.03 per GB-month stored |
| Secrets Manager | 0.40 per secret-month |
| CloudFront (United States) | 0.085 per GB (first 10 TB); 0.0100 per 10,000 HTTPS requests |

Estimate, not measured, for 7 days with everything on: about 19 USD for the app alone (load balancer 3.78, LCU up to
1.34, 4 public IPs 3.36, Fargate 1 vCPU and 4 GB 9.79, other items under 1), about 30 USD with an Airflow task of
the same size (estimated before the Airflow task was set to 3 GB).

Measured (Cost Explorer, read 18 December 2026, estimated by AWS and not final; `reports/aws_cost_measured.md`):
3.9872 USD of usage from 1 to 17 December 2026 before credits, all covered by credits, so 0.00 USD charged. The
largest items are Virtual Private Cloud 2.0383, S3 0.9519 and EC2 - Other 0.8602; ECS shows 0.0905 because
17 December, when the deployment started, is most likely not complete yet. Charges before 17 December come before
the deployment.

## 11. Planned, not built

- **Airflow in Deploy**: building and deploying `eligo-airflow` on merge is not built; it is updated by hand.

## 12. Tear-down (after grading)

Order matters: a resource cannot be deleted while another one still uses it.

1. Delete the repository variable `AWS_DEPLOY_ROLE_ARN` on GitHub, so a later merge skips Deploy instead of failing.
2. CloudFront `E1HHAJFM8J829R` and `E37KI4YYIZMQPT`: disable each, wait until it is deployed, then delete it.
3. Services `eligo` and `eligo-airflow`: set the desired count to 0, then delete them.
4. Load balancer `eligo-alb` (both listeners go with it), then target groups `eligo-app-tg` and `eligo-airflow-tg`.
5. Cluster `eligo`.
6. Task definitions: deregister every revision of families `eligo` and `eligo-airflow`, then delete them.
7. ECR repositories `eligo-app`, `eligo-api`, `eligo-mcp`, `eligo-airflow`, with their images.
8. Log groups `/ecs/eligo-app`, `/ecs/eligo-api`, `/ecs/eligo-mcp`, `/ecs/eligo-airflow`.
9. Security groups: `eligo-task-sg` first (its rules refer to `eligo-alb-sg`), then `eligo-alb-sg` and
   `eligo-alb-airflow-sg`.
10. IAM roles `eligo-github-deploy` and `eligo-ecs-task-execution` (remove their policies first), then the OIDC
    provider `token.actions.githubusercontent.com`.
11. Secrets under `eligo/` (`eligo/airflow-password`, and `eligo/anthropic-api-key` if created). Secrets Manager waits
    7 to 30 days before deleting unless `--force-delete-without-recovery` is given.

Leave the default VPC, the S3 bucket `eligo-dvc` (the DVC remote) and any resource not tagged `Project=eligo`.

## 13. Known limits

- One task per service, no autoscaling.
- The app has no login. The public address shows only synthetic Synthea patients.
- HTTP between CloudFront and the load balancer is not encrypted.
- Ledger files inside the container are lost when the task stops; the copies in CloudWatch Logs are kept 7 days.
- Deploy does not wait for CI (section 7).
- Airflow runs the fixture only, keeps its run history in SQLite inside the container, and is updated by hand
  (section 5).
