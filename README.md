# CI/CD Demo — GitHub Actions → ECR → k3s on AWS EC2

> End-to-end automated pipeline: every push runs tests, scans for vulnerabilities, and deploys to a live Kubernetes cluster on AWS — with automatic rollback on failure.

**Live app:** http://cicd-demo.13.235.86.79.nip.io

```
┌─────────────┐    ┌──────────────────────────────────────────────────────┐    ┌──────────────────┐
│  git push   │───▶│              GitHub Actions Pipeline                  │───▶│  EC2 + k3s       │
└─────────────┘    │  test → build → ECR push → scan → SSM deploy → smoke │    │  ap-south-1      │
                   └──────────────────────────────────────────────────────┘    └──────────────────┘
```

---

## What This Project Does

A Python web app serves a live HTML dashboard and a JSON API. Every push to GitHub automatically runs tests, builds a Docker image, scans it for vulnerabilities, and deploys it to a single-node Kubernetes cluster on AWS — with zero stored credentials and automatic rollback if the deploy fails.

---

## Live App

The app serves an HTML landing page at `/` showing the deployed commit SHA, all API endpoints and the full tech stack. No domain purchase needed — uses [nip.io](https://nip.io) free wildcard DNS.

| URL | What you see |
|---|---|
| `http://cicd-demo.13.235.86.79.nip.io` | HTML dashboard (dark theme, live version) |
| `http://cicd-demo.13.235.86.79.nip.io/health` | `{"status": "ok"}` |
| `http://cicd-demo.13.235.86.79.nip.io/version` | Deployed commit SHA |
| `http://cicd-demo.13.235.86.79.nip.io/metrics` | Request count, error count, uptime |
| `http://cicd-demo.13.235.86.79.nip.io/error` | 500 response — triggers CloudWatch alarm |

---

## Features

| Feature | Tool | Detail |
|---|---|---|
| HTML landing page | Python stdlib | Served at `/`, shows live version and endpoints |
| Unit tests (4) | Python unittest | Run on every push, any branch — blocks deploy on failure |
| Docker build check | Docker | Validates image builds correctly on every push |
| Container registry | AWS ECR | Images tagged by commit SHA, stored in ap-south-1 |
| Vulnerability scanning | ECR scan-on-push | Automatically scans every pushed image |
| Security gate | GitHub Actions | Blocks deploy if any CRITICAL CVE found |
| Keyless AWS auth | GitHub OIDC + IAM | Short-lived JWT — no stored AWS keys anywhere |
| Infrastructure as code | Terraform | All AWS resources defined, versioned, reproducible |
| Container orchestration | k3s | Real Kubernetes API without EKS control plane cost |
| Remote execution | AWS SSM | Deploy commands sent to EC2 — no SSH port open |
| Rolling deploy | kubectl | Zero-downtime: new pod ready before old one removed |
| Automatic rollback | kubectl rollout undo | Failed readiness probe triggers instant rollback |
| Structured logging | JSON stdout | Every request logged with level, path, status, version |
| Log streaming | CloudWatch Agent | Pod logs shipped to `/cicd-demo/app` log group |
| Error alerting | CloudWatch Alarm | Triggers when ERROR log count >= 1 in 60 seconds |
| Smoke test | curl | Confirms new commit SHA is live after every deploy |
| Free domain | nip.io | `cicd-demo.13.235.86.79.nip.io` — no signup needed |

---

## Architecture

```
GitHub Actions Runner
  │
  ├── OIDC token ──▶ AWS STS ──▶ IAM Role (cicd-demo-github)
  │                                    │
  ├── docker push ──────────────▶ ECR Repository (cicd-demo)
  │                                    │ scan-on-push → blocks CRITICAL CVEs
  │
  └── SSM SendCommand ──▶ EC2 t3.small (ap-south-1)
                               │
                               ├── k3s (Kubernetes)
                               │     └── Deployment: web (1 replica)
                               │           ├── Rolling update (maxSurge: 1)
                               │           ├── Readiness probe: GET /health
                               │           └── Rollback on probe failure
                               │
                               ├── IAM Role (cicd-demo-ec2)
                               │     ├── AmazonSSMManagedInstanceCore
                               │     ├── AmazonEC2ContainerRegistryReadOnly
                               │     └── CloudWatchAgentServerPolicy
                               │
                               └── CloudWatch Agent
                                     └── /cicd-demo/app log group
                                           ├── Metric filter: ERROR lines
                                           └── Alarm: count >= 1 per 60s
```

---

## Repository Structure

```
cicd-demo/
├── app/
│   ├── __init__.py
│   └── server.py          # Python app — HTML page + JSON API
├── tests/
│   ├── __init__.py
│   └── test_app.py        # 4 unit tests
├── deploy/
│   └── deploy.sh          # k3s deploy + rollback script
├── infra/
│   ├── main.tf            # All AWS resources (Terraform)
│   └── userdata.sh        # EC2 bootstrap: k3s + CloudWatch agent
├── .github/
│   └── workflows/
│       └── cicd.yml       # GitHub Actions pipeline
├── Dockerfile             # Non-root Alpine image
└── README.md
```

---

## Manual Setup Steps (One Time)

### 1. AWS Account and IAM User
- Created a new AWS account (free tier / $100 credits)
- Logged in as root → IAM → Users → Create user `cicd-admin`
- Attached `AdministratorAccess` policy
- Created Access Key → copied Key ID and Secret
- Ran on local machine:
```bash
aws configure
# AWS Access Key ID: AKIA...
# AWS Secret Access Key: ...
# Default region: ap-south-1
# Output format: json
```
- Verified with: `aws sts get-caller-identity`

### 2. S3 Bucket for Terraform State
```bash
aws s3 mb s3://cicd-demo-state-595786915143 --region ap-south-1
```
Bucket name uses account ID to guarantee global uniqueness.

### 3. GitHub Repository
- Created empty public repo `cicd-demo` at github.com
- No README, no .gitignore (added via commits for clean history)

### 4. Terraform — Provision All AWS Infrastructure
```bash
cd infra
terraform init \
  -backend-config="bucket=cicd-demo-state-595786915143" \
  -backend-config="region=ap-south-1"

terraform apply -var "github_sub_prefix=repo:bhagwatborole/cicd-demo"
```

Resources created:
- ECR repository `cicd-demo` with scan-on-push
- EC2 t3.small (Amazon Linux 2023) with k3s via userdata
- Security group: port 80 open, no SSH
- IAM role for EC2 (SSM + ECR pull + CloudWatch write)
- IAM OIDC provider trusting `token.actions.githubusercontent.com`
- IAM role `cicd-demo-github` for GitHub Actions (keyless deploy)
- CloudWatch log group `/cicd-demo/app` (7 day retention)
- CloudWatch metric filter counting ERROR lines
- CloudWatch alarm triggering on errors >= 1

### 5. Set GitHub Repository Variables
Terraform outputs 3 values. Add them as repository variables:
Settings → Secrets and variables → Actions → Variables

| Variable | Example Value |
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

## Pipeline — Step by Step (Automated)

```
Every push (any branch)
  └── test job
        ├── actions/checkout@v5
        ├── python3 -m unittest    ← 4 unit tests (health, version, 404, HTML)
        └── docker build           ← validates Dockerfile syntax and build

Push to main only (needs test to pass)
  └── deploy job
        ├── OIDC login             ← GitHub JWT → AWS STS → temp credentials
        ├── ECR login              ← docker login via aws-actions/amazon-ecr-login
        ├── docker build + push    ← image tagged with full commit SHA
        ├── ECR scan wait          ← waits for AWS to complete vulnerability scan
        ├── security gate          ← reads CRITICAL count, exits 1 if any found
        ├── SSM send-command       ← base64 encodes deploy.sh, sends to EC2
        │     ├── ECR login on EC2
        │     ├── kubectl apply    ← Deployment + LoadBalancer Service
        │     ├── readiness probe  ← GET /health must return 200
        │     ├── rollout status   ← waits up to 120s
        │     └── rollback         ← kubectl rollout undo if timeout/failure
        └── smoke test             ← curl /version, grep for commit SHA
```

---

## Unit Tests (4 tests)

| Test | What it checks |
|---|---|
| `test_health` | `/health` returns HTTP 200 |
| `test_version` | `/version` response contains `version` key |
| `test_unknown` | unknown path returns HTTP 404 |
| `test_home_is_html` | `/` returns HTTP 200 with `html` content type |

---

## Rollback Demo

To demonstrate automatic rollback:
1. Set `PROBE=/broken` in `deploy/deploy.sh`
2. Commit and push — readiness probe fails, k3s rolls back automatically
3. Old version continues serving — zero downtime
4. Revert: `git revert HEAD && git push`

---

## CloudWatch Alarm Demo

Open `http://cicd-demo.13.235.86.79.nip.io/error` — returns a 500, logs `ERROR` to CloudWatch. The metric filter counts it and the alarm triggers within 60 seconds. Visible in AWS Console → CloudWatch → Alarms.

---

## Design Decisions

- **k3s over EKS** — real Kubernetes API, rolling updates and rollback, zero control plane cost (~$0 vs ~$75/month for EKS)
- **OIDC over stored keys** — GitHub JWT tokens are short-lived, scoped to one repo and branch, no rotation needed, no secret leaks possible
- **SSM over SSH** — no inbound ports open, no key management, full audit trail in CloudWatch
- **ECR scan gate** — critical CVEs block deploy automatically, not just reported
- **nip.io** — free wildcard DNS, no domain purchase, works instantly with any IP
- **Single EC2** — sufficient for a demo; production would use EKS across multiple AZs with auto-scaling

---

## Cleanup (Avoid AWS Charges)

```bash
cd infra && terraform destroy
aws s3 rb s3://cicd-demo-state-595786915143 --force
```

---

## In Production

- EKS across 3 AZs with Horizontal Pod Autoscaler
- HTTPS with ACM certificate behind Application Load Balancer
- PR-based approvals before deploy to production
- Prometheus + Grafana for metrics dashboards
- Separate staging environment with identical Terraform config
- Image signing with AWS Signer
