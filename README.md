# CI/CD Demo — GitHub Actions → ECR → k3s on AWS EC2

> End-to-end automated pipeline: every push runs tests, scans for vulnerabilities, and deploys to a live Kubernetes cluster on AWS — with automatic rollback on failure.

**Live app:** http://cicd-demo.13.235.86.79.nip.io

```
┌─────────────┐    ┌──────────────────────────────────────────────────────┐    ┌─────────────────┐
│  git push   │───▶│              GitHub Actions Pipeline                  │───▶│   EC2 + k3s     │
└─────────────┘    │  test → build → ECR push → scan → SSM deploy → smoke │    │  ap-south-1     │
                   └──────────────────────────────────────────────────────┘    └─────────────────┘
```

---

## What This Project Does

A Python JSON API is automatically tested, containerised, security-scanned and deployed to a single-node Kubernetes cluster on AWS on every push to `main`. No stored AWS credentials anywhere — GitHub authenticates to AWS using OIDC.

---

## Features Used

| Feature | Tool | Purpose |
|---|---|---|
| Unit testing | Python unittest | 3 tests run on every push, any branch |
| Docker build check | Docker | Validates image builds on every push |
| Container registry | AWS ECR | Stores versioned Docker images tagged by commit SHA |
| Vulnerability scanning | ECR scan-on-push | Blocks deploy if CRITICAL CVEs found |
| Keyless auth | GitHub OIDC + AWS IAM | No stored AWS keys — GitHub proves identity via JWT |
| Infrastructure as code | Terraform | All AWS resources defined, versioned and reproducible |
| Container orchestration | k3s (lightweight Kubernetes) | Real Kubernetes without EKS cost |
| Remote execution | AWS SSM | Deploy commands sent to EC2 without opening SSH port |
| Automatic rollback | kubectl rollout undo | Failed readiness probe triggers instant rollback |
| Observability | CloudWatch Logs + Alarm | App logs streamed, error count alarms on threshold |
| Smoke test | curl | Confirms new version SHA is live after every deploy |
| Free DNS | nip.io | Pretty URL without buying a domain |

---

## API Endpoints

| Endpoint | Response |
|---|---|
| `GET /` | Welcome message + version |
| `GET /health` | `{"status": "ok"}` |
| `GET /version` | Current deployed commit SHA |
| `GET /metrics` | Request count, error count, uptime |
| `GET /error` | Triggers a 500 (used to test CloudWatch alarm) |

---

## Architecture

```
GitHub Actions Runner
  │
  ├── OIDC token ──▶ AWS STS ──▶ IAM Role (cicd-demo-github)
  │                                    │
  ├── docker push ──────────────▶ ECR Repository
  │                                    │ scan-on-push
  │                                    ▼
  │                              ECR Image Scan
  │                              (blocks on CRITICAL)
  │
  └── SSM SendCommand ──▶ EC2 t3.small (ap-south-1)
                               │
                               ├── k3s (Kubernetes)
                               │     └── Deployment: web
                               │           └── Pod: python app
                               │
                               ├── IAM Role (cicd-demo-ec2)
                               │     ├── SSM access
                               │     ├── ECR pull
                               │     └── CloudWatch write
                               │
                               └── CloudWatch Agent
                                     └── /cicd-demo/app log group
                                           └── ERROR metric → Alarm
```

---

## Manual Setup Steps (One Time)

### 1. AWS Account and IAM User
- Created a new AWS account (free tier / credits)
- Created IAM user `cicd-admin` with `AdministratorAccess`
- Generated Access Key + Secret Key
- Ran `aws configure` with region `ap-south-1`

### 2. S3 Bucket for Terraform State
```bash
aws s3 mb s3://cicd-demo-state-595786915143 --region ap-south-1
```

### 3. GitHub Repository
- Created empty public repo `cicd-demo` at github.com
- No README, no .gitignore (added via commits)

### 4. Terraform — Provision All AWS Infrastructure
```bash
cd infra
terraform init \
  -backend-config="bucket=cicd-demo-state-595786915143" \
  -backend-config="region=ap-south-1"

terraform apply -var "github_sub_prefix=repo:bhagwatborole/cicd-demo"
```

This creates:
- ECR repository with scan-on-push enabled
- EC2 t3.small running Amazon Linux 2023
- k3s installed via userdata script
- Security group (port 80 open, no SSH)
- IAM role for EC2 (SSM + ECR + CloudWatch)
- IAM OIDC provider trusting GitHub Actions
- IAM role for GitHub Actions (keyless deploy)
- CloudWatch log group, metric filter and alarm

### 5. Set GitHub Repository Variables
From Terraform outputs, add 3 variables in GitHub repo:
Settings → Secrets and variables → Actions → Variables

| Variable | Value |
|---|---|
| `AWS_ROLE_ARN` | `arn:aws:iam::595786915143:role/cicd-demo-github` |
| `INSTANCE_ID` | `i-09f78ce33e4457856` |
| `APP_URL` | `http://13.235.86.79` |

### 6. Push Code in 6 Structured Commits
```bash
git init -b main
git remote add origin git@github.com:bhagwatborole/cicd-demo.git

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
git commit -m "ci: add test, scan and deploy pipeline"

git push -u origin main
```

The pipeline triggers on the final push and deploys automatically.

---

## Pipeline Steps (Automated on Every Push)

```
Every push (any branch)
  └── test job
        ├── python3 -m unittest   ← 3 unit tests
        └── docker build          ← validates Dockerfile

Push to main only
  └── deploy job (needs: test)
        ├── OIDC login to AWS     ← no stored keys
        ├── ECR login
        ├── docker build + push   ← tagged with commit SHA
        ├── ECR scan wait         ← waits for vulnerability scan
        ├── security gate         ← fails if CRITICAL CVEs found
        ├── SSM send-command      ← runs deploy.sh on EC2
        │     ├── kubectl apply   ← rolling update
        │     ├── readiness probe ← health check before traffic
        │     └── rollback        ← kubectl rollout undo on failure
        └── smoke test            ← curl /version confirms new SHA live
```

---

## Rollback Demo

To demonstrate automatic rollback:
1. Set `PROBE=/broken` in `deploy/deploy.sh`
2. Commit and push — the readiness probe fails, k3s rolls back to previous version
3. Old version continues serving traffic
4. Revert: `git revert HEAD && git push`

---

## CloudWatch Alarm Demo

Open `http://cicd-demo.13.235.86.79.nip.io/error` once — this returns a 500, which logs `ERROR` to CloudWatch. The metric filter counts it and the alarm triggers within 60 seconds.

---

## Design Decisions

- **k3s over EKS** — real Kubernetes API, rolling updates and rollback, zero control plane cost (~$15/month vs ~$75/month for EKS)
- **OIDC over stored keys** — GitHub JWT tokens are short-lived and scoped to one repo and branch, no rotation needed
- **SSM over SSH** — no inbound ports open, no key management, full audit trail in CloudWatch
- **ECR scan gate** — critical CVEs block deploy automatically, not just reported
- **Single EC2** — sufficient for a demo; production would use EKS across multiple AZs

---

## Cleanup (Avoid AWS Charges)

```bash
cd infra && terraform destroy
aws s3 rb s3://cicd-demo-state-595786915143 --force
```

---

## In Production

- EKS across 3 AZs with auto-scaling
- HTTPS with ACM certificate behind ALB
- PR-based approvals before deploy to production
- Prometheus + Grafana for metrics
- Separate staging environment
