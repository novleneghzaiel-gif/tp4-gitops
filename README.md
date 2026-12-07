# TP4 - GitOps, ArgoCD et Observabilité

## Architecture
```
GitHub (SSOT) ──pull──> ArgoCD ──> Kubernetes (kind)
  argocd/root-app.yaml  (App-of-Apps)
    ├─ monitoring-stack   (wave 0)  kube-prometheus-stack (Helm) -> ns monitoring
    ├─ monitoring-config  (wave 1)  ServiceMonitors ArgoCD + PrometheusRule + dashboard Grafana
    └─ tp4-app            (wave 2)  Kustomize overlays/dev -> ns demo
```
- `app/` : API FastAPI exposant `/metrics` (compteur `app_http_requests_total`, histogramme de latence).
- `k8s/app/` : Kustomize `base/` + `overlays/dev/` (replicas et tag d'image pilotés depuis l'overlay).
- `argocd/` : définitions déclaratives des Applications (automated sync, prune, selfHeal).
- `monitoring/config/` : `ServiceMonitor` (argocd-metrics, argocd-server-metrics, argocd-repo-server), règles d'alerte, `tp4-dashboard.json` (export Grafana, chargé par le sidecar).

## Choix techniques
- Kustomize : overlays simples, pas de templating.
- App-of-Apps + sync waves : la stack Prometheus (CRDs) est prête avant les ServiceMonitors.
- `progressDeadlineSeconds: 60` : un mauvais tag d'image passe en Degraded en ~1 min (au lieu de 10).
- ServerSideApply pour kube-prometheus-stack (CRDs volumineuses).

## Requêtes PromQL
| Objet | Requête |
|---|---|
| Health apps | `sum by (name, health_status) (argocd_app_info)` |
| Sync status | `sum by (name, sync_status) (argocd_app_info)` |
| Synchronisations | `sum by (name) (increase(argocd_app_sync_total[5m]))` |
| Appels Git | `sum by (request_type) (increase(argocd_git_request_total[5m]))` |
| Pods desired/available/unavailable | `kube_deployment_spec_replicas`, `kube_deployment_status_replicas_available`, `kube_deployment_status_replicas_unavailable` |
| CPU | `sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="demo",container!=""}[2m]))` |
| Mémoire | `sum by (pod) (container_memory_working_set_bytes{namespace="demo",container!=""})` |
| Redémarrages | `sum by (pod) (increase(kube_pod_container_status_restarts_total{namespace="demo"}[10m]))` |
| Requêtes app | `sum by (path, status) (rate(app_http_requests_total[1m]))` |

## Alerting
- `ArgoCDAppDegraded` : `argocd_app_info{health_status="Degraded"} == 1` pendant 1 min
- `ArgoCDAppOutOfSync` : `argocd_app_info{sync_status="OutOfSync"} == 1` pendant 2 min
- `PodImagePullOrCrashLoop` : pod en ImagePullBackOff / ErrImagePull / CrashLoopBackOff pendant 1 min

## Limites et bonnes pratiques (recul critique)
- Mot de passe Grafana en clair (démo) : en prod, Sealed Secrets / External Secrets.
- Version du chart non épinglée (`*`) : à épingler en prod.
- Rollback ArgoCD impossible avec auto-sync actif : désactiver l'auto-sync ou faire un `git revert` (préférable en GitOps).
- Dépôt public sans credentials ; en prod : dépôt privé + deploy key, RBAC ArgoCD, AppProjects restreints.
