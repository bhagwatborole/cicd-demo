# CI/CD Demo -- GitHub Actions -> ECR -> k3s on AWS EC2

> End-to-end automated pipeline: every push runs tests, scans for vulnerabilities, and deploys to a live Kubernetes cluster on AWS -- with automatic rollback on failure.

Live app: http://cicd-demo.<YOUR_EC2_IP>.nip.io

---

## Pipeline Flow

```mermaid
flowchart TD
    DEV([Developer\ngit push]) --> BRANCH{Changed\npath?}

    BRANCH -- infra/** --> INFRA
    BRANCH -- app/tests/deploy --> GH

    subgraph INFRA [infra.yml -- Infrastructure Pipeline]
        direction TB
        I1[Checkout] --> I2[OIDC login to AWS]
        I2 --> I3[Terraform init]
        I3 --> I4[Terraform plan]
        I4 --> I5{PR or\nmain push?}
        I5 -- PR --> I6[Post plan as\nPR comment]
        I5 -- main push --> I7[Terraform apply\nauto-approve]
        I7 --> I8([Infra updated])
    end

    subgraph GH [cicd.yml -- App Pipeline]
        direction TB
        T1[Checkout code] --> T2[Run 4 unit tests]
        T2 --> T3[Docker build check]
        T3 --> D1{main branch?}
        D1 -- No --> STOP([Stop])
        D1 -- Yes --> D2[OIDC login to AWS]
        D2 --> D3[Build + push image\ntagged with commit SHA]
        D3 --> D4[ECR vulnerability scan]
        D4 --> D5{CRITICAL\nCVEs found?}
        D5 -- Yes --> BLOCK([Deploy blocked])
        D5 -- No --> D6[SSM send-command\nto EC2]
        D6 --> D7[Smoke test\ncurl /version]
    end

    subgraph AWS [AWS -- ap-south-1]
        direction TB
        ECR[(ECR\ncicd-demo)] --> EC2
        subgraph EC2 [EC2 t3.small]
            K1[kubectl apply\nDeployment + Service] --> K2{Readiness\nprobe /health}
            K2 -- Pass --> K3([New version live])
            K2 -- Fail --> K4[kubectl rollout undo\nOld version restored]
        end
        EC2 --> CW[CloudWatch\nLogs + Alarm]
    end

    I7 --> AWS
    D3 --> ECR
    D6 --> EC2
    D7 --> LIVE([cicd-demo.<YOUR_EC2_IP>.nip.io])

    style INFRA fill:#1a2e1a,stroke:#334155,color:#e2e8f0
    style GH fill:#1e293b,stroke:#334155,color:#e2e8f0
    style AWS fill:#1a1f2e,stroke:#334155,color:#e2e8f0
    style EC2 fill:#0f172a,stroke:#334155,color:#e2e8f0
    style BLOCK fill:#7f1d1d,stroke:#ef4444,color:#fca5a5
    style K3 fill:#14532d,stroke:#22c55e,color:#86efac
    style K4 fill:#78350f,stroke:#f59e0b,color:#fde68a
    style STOP fill:#1e293b,stroke:#475569,color:#94a3b8
    style I8 fill:#14532d,stroke:#22c55e,color:#86efac
```

---

## What This Project Does

A Python web app serves a live HTML dashboard and a JSON API. Every push to GitHub automatically runs 4 unit tests, builds a Docker image, scans it for critical vulnerabilities, and deploys it to a single-node Kubernetes cluster on AWS -- with zero stored credentials and automatic rollback if the deploy fails.

Any change to `infra/**` triggers a separate pipeline that runs `terraform plan` (posted as a PR comment) or `terraform apply` (on main push) -- no manual Terraform runs needed after initial setup.

The HTML page (`app/index.html`) is kept separate from the Python server (`app/server.py`) for clean separation of concerns. The server loads it at startup and injects the live version (commit SHA) using `str.replace`.

---

## Live App

| URL | Response |
|---|---|
| `http://cicd-demo.<YOUR_EC2_IP>.nip.io` | HTML dashboard -- dark theme, live commit SHA, endpoints, tech stack |
| `/health` | `{"status": "ok"}` |
| `/version` | `{"version": "<commit-sha>"}` |
| `/metrics` | `{"requests": N, "errors": N, "uptime_seconds": N}` |
| `/error` | `{"error": "test error for the alarm"}` -- triggers CloudWatch alarm |

---

## Features

| # | Feature | Tool | Detail |
|---|---|---|---|
| 1 | HTML landing page | Python stdlib | `index.html` loaded at startup, version injected via `str.replace` |
| 2 | Unit tests (4) | Python unittest | Runs on every push, any branch -- blocks pipeline on failure |
| 3 | Docker build check | Docker | Validates image builds on every push before deploy |
| 4 | Container registry | AWS ECR | Images tagged by full commit SHA, immutable history |
| 5 | Vulnerability scanning | ECR scan-on-push | AWS scans every image automatically on push |
| 6 | Security gate | GitHub Actions | Pipeline exits 1 if CRITICAL CVE count > 0 |
| 7 | Keyless AWS auth | GitHub OIDC + IAM | Short-lived JWT token -- no stored keys, no rotation |
| 8 | Infrastructure as code | Terraform | All 14 AWS resources defined, versioned, reproducible |
| 8a | Automated infra pipeline | GitHub Actions | `infra.yml` -- plan on PR (posted as comment), apply on main push |
| 8b | Infra concurrency lock | GitHub Actions | `concurrency: infra-$ref` -- prevents parallel Terraform runs |
| 9 | Container orchestration | k3s | Full Kubernetes API -- rolling updates, rollback, probes |
| 10 | Remote execution | AWS SSM | deploy.sh sent to EC2 -- no SSH port open, full audit trail |
| 11 | Rolling deploy | kubectl | maxSurge: 1, maxUnavailable: 0 -- zero downtime |
| 12 | Automatic rollback | kubectl rollout undo | Readiness probe failure triggers instant rollback |
| 13 | Structured logging | JSON stdout | Every request: level, path, status, version |
| 14 | Log streaming | CloudWatch Agent | Pod logs -> `/cicd-demo/app` log group |
| 15 | Error alerting | CloudWatch Alarm | Triggers when ERROR count >= 1 per 60 seconds |
| 16 | Smoke test | curl | Confirms new commit SHA is live after every deploy |
| 17 | Free domain | nip.io | `cicd-demo.<YOUR_EC2_IP>.nip.io` -- no signup, instant |

---

## Repository Structure

```
cicd-demo/
+-- app/
|   +-- __init__.py
|   +-- server.py       # HTTP server -- routes, logging, loads index.html
|   +-- index.html      # HTML dashboard -- pure HTML/CSS, no framework
+-- tests/
|   +-- __init__.py
|   +-- test_app.py     # 4 unit tests for route() function
+-- deploy/
|   +-- deploy.sh       # kubectl apply + readiness check + rollback
+-- infra/
|   +-- main.tf         # All AWS resources (Terraform)
|   +-- userdata.sh     # EC2 bootstrap: k3s install + CloudWatch agent
+-- .github/
|   +-- workflows/
|       +-- cicd.yml    # App pipeline: test -> scan -> deploy
|       +-- infra.yml   # Infra pipeline: terraform plan/apply
+-- Dockerfile          # python:3.13-alpine, non-root user 10001
+-- README.md
```

---

## Manual Setup (One Time)

### Step 1 -- AWS Account and IAM User
```
AWS Console (root) -> IAM -> Users -> Create user
  Name: cicd-admin
  Policy: AdministratorAccess
  -> Security credentials -> Create access key -> CLI
```
```bash
aws configure
# Access Key ID:     AKIA...
# Secret Access Key: ...
# Region:            ap-south-1
# Output:            json

aws sts get-caller-identity   # verify -- must show cicd-admin, not root
```

### Step 2 -- S3 Bucket for Terraform State
```bash
aws s3 mb s3://cicd-demo-state-<YOUR_ACCOUNT_ID> --region ap-south-1
```

### Step 3 -- GitHub Repository
- Create empty public repo `cicd-demo` at github.com
- No README, no .gitignore (added via commits)

### Step 4 -- Terraform (one-time manual apply)
```bash
cd infra
terraform init \
  -backend-config="bucket=cicd-demo-state-<YOUR_ACCOUNT_ID>" \
  -backend-config="region=ap-south-1"

terraform apply -var "github_sub_prefix=repo:<YOUR_GITHUB_USERNAME>/cicd-demo"
```

After this, all future infra changes are applied automatically via `infra.yml`.

Creates 14 AWS resources:

| Resource | Purpose |
|---|---|
| ECR repository | Stores Docker images, scan-on-push enabled |
| EC2 t3.small | Runs k3s, Amazon Linux 2023 |
| Security group | Port 80 open, no SSH (22 closed) |
| IAM role (EC2) | SSM + ECR pull + CloudWatch write |
| IAM instance profile | Attaches role to EC2 |
| IAM OIDC provider | Trusts GitHub Actions JWT tokens |
| IAM role (GitHub) | Assumed by GitHub Actions via OIDC |
| IAM role policy | ECR, SSM, S3, EC2, IAM, CloudWatch permissions |
| CloudWatch log group | `/cicd-demo/app`, 7 day retention |
| CloudWatch metric filter | Counts lines containing `ERROR` |
| CloudWatch alarm | Triggers when error count >= 1 per 60s |

### Step 5 -- GitHub Repository Variables
```
GitHub repo -> Settings -> Secrets and variables -> Actions -> Variables
```

| Variable | Value |
|---|---|
| `AWS_ROLE_ARN` | `arn:aws:iam::<YOUR_ACCOUNT_ID>:role/cicd-demo-github` |
| `INSTANCE_ID` | `<from terraform output>` |
| `APP_URL` | `http://<from terraform output>` |
| `TF_STATE_BUCKET` | `cicd-demo-state-<YOUR_ACCOUNT_ID>` |
| `TF_VAR_GITHUB_SUB` | `repo:<YOUR_GITHUB_USERNAME>/cicd-demo` |

### Step 6 -- Push Code
```bash
git init -b main
git remote add origin git@github.com:<YOUR_GITHUB_USERNAME>/cicd-demo.git

git add .gitignore app tests
git commit -m "feat: add API with health, version and metrics"

git add Dockerfile
git commit -m "build: add non-root Alpine Dockerfile"

git add infra
git commit -m "infra: add Terraform for EC2, ECR, IAM and alarm"

git add deploy
git commit -m "feat: add k3s deploy script with rollback"

git add README.md
git commit -m "docs: add setup, architecture and decisions"

git add .github
git commit -m "ci: add test, scan, deploy and infra pipelines"

git push -u origin main   # triggers first deploy
```

> Any future change to `infra/**` automatically triggers `infra.yml` -- no manual `terraform apply` needed.

---

## Infrastructure Pipeline

The `infra.yml` workflow automates all Terraform operations -- no manual `terraform apply` ever needed after initial setup.

| Trigger | What happens |
|---|---|
| PR touching `infra/**` | `terraform plan` runs, output posted as a PR comment |
| Push to `main` touching `infra/**` | `terraform apply -auto-approve` runs |
| Concurrent runs | Blocked by `concurrency: infra-${{ github.ref }}` -- only one Terraform run at a time |

Variables passed to Terraform via env:
```
TF_VAR_state_bucket      -> vars.TF_STATE_BUCKET
TF_VAR_github_sub_prefix -> vars.TF_VAR_GITHUB_SUB
```

The IAM role used by GitHub Actions (`cicd-demo-github`) has permissions for:
- S3 (read/write state bucket)
- EC2, IAM, OIDC provider (create/manage infra resources)
- ECR (repository management)
- CloudWatch (log groups, metric filters, alarms)
- SSM (send-command for app deploys)

---

## Unit Tests

```
tests/test_app.py
+-- test_health        -> GET /health returns 200
+-- test_version       -> GET /version response contains "version" key
+-- test_unknown       -> GET /nope returns 404
+-- test_home_is_html  -> GET / returns 200 with kind="html"
```

Run locally:
```bash
python3 -m unittest discover -s tests -t . -v
```

---

## Rollback Demo

```bash
# 1. Break the readiness probe
sed -i 's|PROBE=/health|PROBE=/broken|' deploy/deploy.sh
git add deploy/deploy.sh
git commit -m "test: demonstrate automatic rollback"
git push

# 2. Watch pipeline -- rollout fails, kubectl rollout undo fires
# 3. Old version still serving at cicd-demo.<YOUR_EC2_IP>.nip.io

# 4. Restore
git revert HEAD
git push
```

---

## CloudWatch Alarm Demo

```bash
curl http://cicd-demo.<YOUR_EC2_IP>.nip.io/error
# Returns 500, logs ERROR to CloudWatch
# Alarm triggers within 60 seconds
# AWS Console -> CloudWatch -> Alarms -> cicd-demo-app-errors
```

---

## Design Decisions

| Decision | Why |
|---|---|
| k3s over EKS | Real Kubernetes API, rolling updates, rollback -- zero control plane cost ($0 vs ~$75/month) |
| OIDC over stored keys | JWT is short-lived, scoped to one repo+branch, no rotation, no leak risk |
| SSM over SSH | No port 22 open, no key management, full audit trail in CloudWatch |
| ECR scan gate | Critical CVEs block deploy -- not just reported |
| Alpine base image | Minimal attack surface, smaller image size |
| nip.io | Free wildcard DNS, no purchase, works instantly with any IP |
| Separate index.html | HTML editable without touching Python; `str.replace` avoids CSS brace conflicts |
| Automated infra pipeline | Infra changes reviewed via PR plan comment, applied on merge -- no manual CLI needed |
| Infra concurrency lock | Prevents two Terraform runs racing on the same state file |

---

## Cleanup -- Delete Everything

### Step 1 -- Destroy all Terraform resources
```bash
cd infra
terraform destroy -var "github_sub_prefix=repo:<YOUR_GITHUB_USERNAME>/cicd-demo"
# type 'yes' when prompted
```
This deletes: EC2, ECR, Security Group, IAM roles, OIDC provider, CloudWatch log group, metric filter, alarm.

### Step 2 -- Delete the S3 state bucket
```bash
aws s3 rm s3://cicd-demo-state-<YOUR_ACCOUNT_ID> --recursive
aws s3 rb s3://cicd-demo-state-<YOUR_ACCOUNT_ID>
```

### Step 3 -- Delete GitHub repository variables
```
GitHub -> cicd-demo repo -> Settings -> Secrets and variables -> Actions -> Variables
Delete: AWS_ROLE_ARN, INSTANCE_ID, APP_URL, TF_STATE_BUCKET, TF_VAR_GITHUB_SUB
```

### Step 4 -- Delete GitHub repository (optional)
```
GitHub -> cicd-demo repo -> Settings -> scroll to bottom -> Delete this repository
Type: <YOUR_GITHUB_USERNAME>/cicd-demo -> confirm
```

### Step 5 -- Delete IAM user access key
```
AWS Console -> IAM -> Users -> cicd-admin -> Security credentials
-> Access keys -> Delete
```

### Step 6 -- Delete IAM user (optional)
```
AWS Console -> IAM -> Users -> cicd-admin -> Delete
Type username to confirm
```

### Step 7 -- Delete local AWS credentials
```bash
del C:\Users\<YOUR_USERNAME>\.aws\credentials
del C:\Users\<YOUR_USERNAME>\.aws\config
```

### Step 8 -- Remove SSH key from GitHub
```
GitHub -> Settings -> SSH and GPG keys -> github_personal -> Delete
```

### Step 9 -- Delete local SSH key and config
```bash
del C:\Users\<YOUR_USERNAME>\.ssh\github_personal
del C:\Users\<YOUR_USERNAME>\.ssh\github_personal.pub
```
Also remove the `Host github.com` block from `C:\Users\<YOUR_USERNAME>\.ssh\config`.

### Step 10 -- Verify nothing is left running
```bash
aws ec2 describe-instances --filters "Name=tag:Name,Values=cicd-demo" --query 'Reservations[].Instances[].InstanceId'
aws ecr describe-repositories --query 'repositories[?repositoryName==`cicd-demo`]'
aws iam list-roles --query 'Roles[?contains(RoleName,`cicd-demo`)].[RoleName]'
aws cloudwatch describe-alarms --alarm-names cicd-demo-app-errors --query 'MetricAlarms[].AlarmName'
```

All commands should return `[]` -- you're fully cleaned up.

---

## Production Improvements

- EKS across 3 AZs with Horizontal Pod Autoscaler
- HTTPS with ACM certificate behind Application Load Balancer
- PR approvals required before production deploy
- Prometheus + Grafana for metrics dashboards
- Separate staging environment with identical Terraform config
- Image signing with AWS Signer
