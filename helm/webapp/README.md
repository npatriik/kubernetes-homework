# Helm chart: c3ijyqhw

A teljes alkalmazást telepíti: Python backend (Deployment, ClusterIP Service, HPA), nginx frontend (Deployment, NodePort Service, ConfigMap), load generator (Deployment, ConfigMap).

## Használat

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace c3ijyq
./deploy.sh                                     # install vagy upgrade
./deploy.sh --set python.image.tag=2.0          # érték felülírása
helm uninstall webapp -n c3ijyq
```

## Fontosabb értékek (`values.yaml`)

| Kulcs | Alapérték |
|---|---|
| `python.image.repository` / `tag` | `npatriik/python-homework` / `1.0` |
| `python.replicas` | `2` |
| `python.service.port` | `31235` |
| `python.resources` | 100m / 500m CPU, 128Mi / 256Mi memória |
| `hpa.enabled` | `true` |
| `hpa.minReplicas` / `maxReplicas` | `2` / `5` |
| `hpa.targetCPUUtilizationPercentage` | `50` |
| `nginx.image.repository` / `tag` | `nginx` / `1.27-alpine` |
| `nginx.replicas` | `1` |
| `nginx.service.type` / `nodePort` | `NodePort` / `31236` |
| `nginx.resources` | 50m / 250m CPU, 64Mi / 128Mi memória |
| `loadGenerator.replicas` | `1` |
| `loadGenerator.resources` | 50m / 200m CPU, 64Mi / 128Mi memória |
| `loadGenerator.config.requestInterval` | `1` |
| `loadGenerator.config.computeDuration` | `5` |
| `loadGenerator.config.concurrentRequests` | `3` |

## Megjegyzések

- A load generator image-e a `python.image` értékekből jön, így mindig ugyanaz, mint a backendé.
- A `BACKEND_URL` és az nginx `proxy_pass` a `python.service.port` értékből készül.
- Az nginx fájljai a `files/` mappában vannak (`.Files.Get`, az `nginx.conf` `tpl`-lel).
- A `checksum/config` annotáció miatt a ConfigMap változásakor a Deployment automatikusan újraindul.
- A namespace-t a `--create-namespace` kapcsoló hozza létre, nem része a chartnak.
