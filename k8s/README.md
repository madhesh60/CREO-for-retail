# Deploying CREO on Kubernetes

Manifests for a small production footprint: one backend pod (CPU), two nginx
frontend pods, and a single-replica MongoDB StatefulSet with persistent storage.

## Prerequisites

- A cluster (minikube, Docker Desktop, EKS/GKE/AKS) and `kubectl`
- Images in a registry. CI publishes `ghcr.io/<owner>/creo-backend` and
  `ghcr.io/<owner>/creo-frontend`; for local clusters build them yourself:

```bash
docker build -t ghcr.io/madhesh60/creo-backend:latest ./backend
docker build -t ghcr.io/madhesh60/creo-frontend:latest --build-arg VITE_API_URL=https://api.creo.example.com ./frontend
# minikube: eval $(minikube docker-env) before building
```

## 1. Secrets and config

```bash
cp k8s/secrets-template.yaml k8s/secrets.yaml   # edit SECRET_KEY (git-ignored)
kubectl apply -f k8s/secrets.yaml
```

Edit the `creo-config` ConfigMap in `backend.yaml` with your public URLs
(`CORS_ORIGINS`, `PUBLIC_BASE_URL`).

## 2. Deploy

```bash
kubectl apply -f k8s/mongo.yaml
kubectl apply -f k8s/backend.yaml
kubectl apply -f k8s/frontend.yaml
kubectl rollout status deployment/creo-backend
kubectl get svc creo-frontend        # external IP / port 80
```

## 3. Verify

```bash
kubectl port-forward svc/creo-backend 8000:8000
curl -s localhost:8000/health | jq
```

## GPU / Stable Diffusion

Build the backend with `--build-arg INSTALL_AI=true`, schedule it on a GPU node
pool, set `CREO_SD_MODE=auto` and raise the memory limit to >= 8Gi. Everything
else (compliance, layout, CV verification, exports) is identical on CPU.

## Clean up

```bash
kubectl delete -f k8s/
```
