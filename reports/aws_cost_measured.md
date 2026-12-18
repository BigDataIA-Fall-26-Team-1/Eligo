# Eligo AWS cost, measured (Cost Explorer)

Read on 18 December 2026 (UTC) with `aws ce get-cost-and-usage`, metric `UnblendedCost`, record type `Usage` (the
cost of what was used, before credits). AWS marks every day below as estimated, not final.

Credits cover all of it: each day also has a `Credit` record of the same amount with a minus sign, so the amount
actually charged is 0.00 USD.

## By service, 1 to 17 December 2026

| Service | Usage cost (USD) |
|---|---|
| Amazon Virtual Private Cloud | 2.0383 |
| Amazon Simple Storage Service | 0.9519 |
| EC2 - Other | 0.8602 |
| Amazon Elastic Container Service | 0.0905 |
| Amazon Elastic Load Balancing | 0.0453 |
| Amazon EC2 Container Registry (ECR) | 0.0006 |
| AWS Payment Cryptography | 0.0004 |
| AWS Secrets Manager, Amazon CloudFront, AmazonCloudWatch, AWS Key Management Service, AWS Glue, Amazon Simple Notification Service | under 0.00005 each |
| **Total** | **3.9872** |

## By day, 10 to 17 December 2026

| Day (UTC) | Usage cost (USD) | Credit (USD) |
|---|---|---|
| 10 December | 0.1819 | -0.1819 |
| 11 December | 0.1819 | -0.1819 |
| 12 December | 0.1819 | -0.1819 |
| 13 December | 0.8425 | -0.8425 |
| 14 December | 0.1823 | -0.1823 |
| 15 December | 0.2358 | -0.2358 |
| 16 December | 0.2426 | -0.2426 |
| 17 December | 0.3050 | -0.3050 |
| **Sum** | **2.3539** | **-2.3539** |

## How to read it

- The deployment's ECS, load balancer and CloudFront resources started on 17 December, and Airflow's task started
  on 17 December at about 23:50 UTC. Cost Explorer adds charges with a delay of up to 24 to 48 hours, so
  17 December is most likely incomplete: it shows 0.0905 USD for ECS, while the Fargate price for 1 vCPU and 4 GB is
  about 1.40 USD per day (`docs/deployment.md` section 10). The weekly estimate in `docs/deployment.md` section 10
  stays the better guide to the cost of running the deployment.
- The charges before 17 December (about 0.18 USD per day from 10 December) come before the Part 9 deployment, from
  services already in the account (Virtual Private Cloud, S3, EC2 - Other). This query does not name the individual
  resources behind them.
- Cost by the `Project` tag: Cost Explorer returned no cost under `Project$eligo`, so the tag is not active as a
  cost allocation tag and cost per tag is not available.
- Each Cost Explorer API request costs 0.01 USD; this report used 5 requests.
- To refresh: rerun the same query (`--filter` on `RECORD_TYPE` = `Usage`, `--group-by` `SERVICE`) with a later end
  date.
