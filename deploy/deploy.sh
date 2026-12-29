#!/bin/bash
set -euo pipefail
IMAGE=$1 VERSION=$2 REGION=$3
PROBE=/health   # rollback demo: change to /broken
export PATH=$PATH:/usr/local/bin KUBECONFIG=/etc/rancher/k3s/k3s.yaml
cloud-init status --wait >/dev/null

kubectl create secret docker-registry ecr --docker-server="${IMAGE%%/*}" \
  --docker-username=AWS --docker-password="$(aws ecr get-login-password --region "$REGION")" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f - <<YAML
apiVersion: apps/v1
kind: Deployment
metadata: {name: web}
spec:
  replicas: 1
  selector: {matchLabels: {app: web}}
  strategy: {rollingUpdate: {maxSurge: 1, maxUnavailable: 0}}
  template:
    metadata: {labels: {app: web}}
    spec:
      imagePullSecrets: [{name: ecr}]
      containers:
      - name: web
        image: $IMAGE
        env: [{name: APP_VERSION, value: "$VERSION"}]
        ports: [{containerPort: 8080}]
        readinessProbe: {httpGet: {path: $PROBE, port: 8080}}
        resources:
          requests: {cpu: 50m, memory: 64Mi}
          limits: {memory: 128Mi}
---
apiVersion: v1
kind: Service
metadata: {name: web}
spec:
  type: LoadBalancer
  selector: {app: web}
  ports: [{port: 80, targetPort: 8080}]
YAML

if ! kubectl rollout status deployment/web --timeout=120s; then
  echo "Rollout failed, rolling back"
  kubectl rollout undo deployment/web
  kubectl rollout status deployment/web --timeout=120s
  exit 1
fi
