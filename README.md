# CI/CD demo: GitHub Actions to k3s on AWS

```mermaid
flowchart LR
  Push --> Test --> ECR[Build, push, scan] --> SSM --> k3s[k3s on EC2] --> Smoke[Smoke test]
  k3s --> CW[CloudWatch logs and alarm]
```

Every push runs tests and a Docker build. Pushes to `main` also deploy.

## Setup
Needs Terraform 1.10+, AWS CLI with your own credentials, and the default VPC.

1. `aws sts get-caller-identity`
2. `aws s3 mb s3://YOUR-UNIQUE-STATE-BUCKET --region ap-south-1`
3. In the GitHub repo, open Settings > Actions > OIDC and copy the subject claim prefix.
4. In `infra/`:
   `terraform init -backend-config="bucket=YOUR-UNIQUE-STATE-BUCKET" -backend-config="region=ap-south-1"`
   `terraform apply -var 'github_sub_prefix=PASTE_PREFIX'`
5. Add the three outputs as repository **variables** (Settings > Secrets and variables > Actions > Variables).

## Choices
- **k3s on one EC2:** real Kubernetes without the EKS control plane fee. Single node, so not highly available.
- **OIDC and SSM:** no stored AWS keys and no SSH port.
- **ECR scan:** critical findings block the deploy.
- **Rollback:** a failed rollout runs `kubectl rollout undo`.

## In production
EKS across multiple AZs, HTTPS behind a load balancer, PR approvals, Prometheus and Grafana.

## Cleanup
`terraform destroy`, then delete the state bucket.
