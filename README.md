# Kubernetes homework – C3IJYQ

Kétrétegű webalkalmazás (nginx + Python) Kubernetesen, HPA-val és Helm charttal.

| | |
|---|---|
| Namespace | `c3ijyq` |
| Image | `npatriik/python-homework:1.0`, `:2.0` (Docker Hub) |
| Backend Service (ClusterIP) | `python-backend:31235` (RandomPort-1) |
| Frontend NodePort | `31236` (RandomPort-2) |
| Helm release / chart | `webapp` / `c3ijyqhw` (`helm/webapp`) |

> A feladatleírás néhány helyen `webapp` namespace-t említ. Mindenhol a `c3ijyq` (Neptun-kód) namespace-t használtam.

---

## 1. Application overview

| Komponens | Típus | Replika | Feladat |
|---|---|---|---|
| `nginx-frontend` | Deployment + NodePort Service | 1 | HTML oldal, reverse proxy a `/api/*` és `/health` útvonalakra |
| `python-backend` | Deployment + ClusterIP Service + HPA | 2–5 | Flask API: `/api/message`, `/api/info`, `/api/compute`, `/health` |
| `python-load-generator` | Deployment | 1 | CPU-terhelés generálása a backend Service felé |

A backend és a load generator **ugyanazt az image-et** használja, a módot az `APP_MODE` környezeti változó választja ki (`server` / `load-generator`).

## 2. Architecture

```mermaid
flowchart LR
    U[Böngésző / curl] -->|NodeIP:31236| N[nginx-frontend<br/>1 replika]
    CMN[(nginx-config<br/>ConfigMap)] -.-> N
    N -->|python-backend:31235| S{{python-backend<br/>ClusterIP Service}}
    L[python-load-generator<br/>1 replika] -->|python-backend:31235| S
    CML[(load-generator-config<br/>ConfigMap)] -.-> L
    S --> P[python-backend Podok<br/>2–5 replika]
    H[python-hpa<br/>CPU 50%] -.->|skáláz| P
```

## 3. Docker image creation

```bash
cd python-app
docker build -t npatriik/python-homework:1.0 .
docker push npatriik/python-homework:1.0

# 2.0 verzió (módosított /api/message)
docker build --build-arg APP_VERSION=2.0 -t npatriik/python-homework:2.0 .
docker push npatriik/python-homework:2.0
```

`python:3.13-slim` alapú, nem root felhasználóval fut, `CMD ["python", "app.py"]`. Futtatás load-generator módban:

```bash
docker run --rm -e APP_MODE=load-generator -e BACKEND_URL=http://host.docker.internal:5000 \
  -e REQUEST_INTERVAL=1 -e COMPUTE_DURATION=2 -e CONCURRENT_REQUESTS=3 npatriik/python-homework:1.0
```

## 4. Kubernetes deployment

A nyers manifestek a `k8s/` mappában vannak.

```bash
kubectl apply --dry-run=server -f k8s/
kubectl apply -f k8s/
```

Az nginx ConfigMap a repóban lévő fájlokból készül:

```bash
kubectl create configmap nginx-config -n c3ijyq \
  --from-file=nginx/nginx.conf --from-file=nginx/index.html \
  --dry-run=client -o yaml > k8s/nginx-configmap.yaml
```

### 4.1 Python backend

![](screenshots/01-python-deployment-yaml-1.png)
![](screenshots/02-python-deployment-yaml-2.png)
![](screenshots/03-python-service-yaml.png)
![](screenshots/04-python-apply-pods-endpoints.png)

Különböző backend hostname-ek a Service-en keresztül:

![](screenshots/05-python-hostnames.png)

### 4.2 Nginx frontend

![](screenshots/06-nginx-conf.png)
![](screenshots/07-nginx-index-html.png)
![](screenshots/08-nginx-configmap-1.png)
![](screenshots/09-nginx-configmap-2.png)
![](screenshots/10-nginx-deployment-yaml-1.png)
![](screenshots/11-nginx-deployment-yaml-2.png)
![](screenshots/12-nginx-service-yaml.png)
![](screenshots/13-nginx-apply-svc.png)

A frontend elérhető a NodePorton:

![](screenshots/14-nginx-frontend-curl.png)

### 4.3 Frissítések (konfiguráció és image)

**Nginx HTML módosítása ConfigMappal.** Az `index.html` restart nélkül, kb. 1 percen belül frissült (a kubelet frissíti a felcsatolt fájlt). Az `nginx.conf` módosításához `kubectl rollout restart deployment/nginx-frontend` kell.

![](screenshots/34-update-nginx-index-html.png)
![](screenshots/35-update-nginx-configmap.png)

**Python image 1.0 → 2.0, rolling update.** A backend és a load generator Deploymentben is `2.0` lett a tag. Az új ReplicaSet (`789c4987d6`) fokozatosan váltotta a régit (`fd56444fc`), kiesés nélkül.

![](screenshots/36-update-python-deployment-2-0.png)
![](screenshots/37-update-loadgen-2-0.png)
![](screenshots/38-update-rolling.png)
![](screenshots/39-update-message-v2.png)
![](screenshots/40-update-rollout-history.png)

**Load-generator konfiguráció módosítása:** lásd az 5. és a 7. fejezetet (`kubectl apply` + `kubectl rollout restart`).

## 5. Load generation

| Paraméter | Leírás | Kezdőérték |
|---|---|---|
| `BACKEND_URL` | Backend Service URL | `http://python-backend:31235` |
| `REQUEST_INTERVAL` | Szünet a batch-ek között (s) | `1` |
| `COMPUTE_DURATION` | Egy számítás hossza (s) | `5` |
| `CONCURRENT_REQUESTS` | Párhuzamos kérések batch-enként | `3` |

A ConfigMap `envFrom`-mal kerül a konténerbe. Módosítás után:

```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n c3ijyq
```

![](screenshots/15-loadgen-configmap.png)
![](screenshots/16-loadgen-deployment-yaml.png)
![](screenshots/17-loadgen-apply-pods.png)

| Kísérlet | Interval / Duration / Concurrency | Backend CPU | Eredmény |
|---|---|---|---|
| Alacsony | 10 / 1 / 1 | 1–70m Podonként, 18–49% | 2 replika |
| Közepes | 1 / 5 / 3 | 281m + 413m, kb. 350% | (HPA előtt mérve) |
| Magas | 1 / 10 / 10 | 290–463m Podonként, 270–430% | 5 replika |

Közepes terhelés (kezdőértékek):

![](screenshots/19b-load-medium-top.png)

Az alacsony és a magas terhelés képei a 7. fejezetben vannak.

## 6. Resource management

| Komponens | CPU request | CPU limit | Memory request | Memory limit |
|---|---|---|---|---|
| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx frontend | 50m | 250m | 64Mi | 128Mi |
| Load generator | 50m | 200m | 64Mi | 128Mi |

1. **Request és limit különbsége:** a request a garantált, lefoglalt mennyiség (ez alapján ütemez a scheduler), a limit a kemény felső határ.
2. **CPU limit túllépése:** a konténert a kernel throttle-olja (lassul), nem állítja le. Magas terhelésnél a backend Podok 500m közelében maradtak.
3. **Memória limit túllépése:** az OOM killer leállítja a konténert (`OOMKilled`), a kubelet újraindítja.
4. **Request és HPA:** a HPA a kihasználtságot a requesthez méri (`használat / request`). Request nélkül nem tud számolni (`<unknown>`).
5. **Legtöbb CPU:** a Python backend. A load generator 1–2m-et, az nginx kb. 1m-et használt.

## 7. HPA

`k8s/python-hpa.yaml`: `autoscaling/v2`, cél `python-backend`, 2–5 replika, CPU 50%.

![](screenshots/18-python-hpa-yaml.png)

**Kapcsolat:** `kihasználtság = CPU-használat / CPU request`, `kívánt replika = ⌈aktuális × kihasználtság / 50%⌉`, 2 és 5 közé szorítva. A 100m-es request miatt egy 500m-en throttle-olt Pod kb. 500%-ot mutat.

A teljes idősor: [`hpa-log.txt`](hpa-log.txt).

### A: minimum replikaszám (alacsony terhelés)

![](screenshots/19-hpa-A-low-load.png)
![](screenshots/20-hpa-A-pods-top.png)

### B: felskálázás (magas terhelés)

2 → 4 → 5 replika kb. 30 s alatt (13:26:42 → 13:27:13), utána 5-ön maradt (`ScalingLimited: TooManyReplicas`).

![](screenshots/21-hpa-B-high-load-configmap.png)
![](screenshots/22-hpa-B-scaled-to-5.png)
![](screenshots/23-hpa-B-describe.png)
![](screenshots/24-hpa-B-events.png)

### C: leskálázás

A load generator leállítása után a CPU kb. 1 percen belül 1%-ra esett. A replikaszám az 5 perces stabilizációs ablak (`ScaleDownStabilized`) után állt vissza 2-re (`New size: 2; reason: All metrics below target`).

![](screenshots/25-hpa-C-stop-load.png)
![](screenshots/26-hpa-C-scaledown-stabilized.png)
![](screenshots/27-hpa-C-back-to-2.png)

## 8. Fault tolerance

### Python backend Pod törlése

A ReplicaSet azonnal új Podot indított (`jqhpm`). A Service közben a megmaradt Podra irányított, **egy kérés sem bukott el**. A HPA replikaszáma 2 maradt.

![](screenshots/28-fault-python-delete.png)
![](screenshots/29-fault-python-curl.png)
![](screenshots/30-fault-python-new-pod.png)
![](screenshots/31-fault-python-hpa-endpoints.png)

### Nginx Pod törlése

Az új Pod (`qj4tz`) kb. 12 s alatt elindult. Mivel csak 1 replika fut, **kb. 8 s kiesés** volt (14:12:33–14:12:41, HTTP `000`).

![](screenshots/32-fault-nginx-delete.png)
![](screenshots/33-fault-nginx-curl.png)

Részletes magyarázat: [`README.txt`](README.txt).

## 9. Helm

Chart: `helm/webapp` (név: `c3ijyqhw`). Leírás: [`helm/webapp/README.md`](helm/webapp/README.md).

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace c3ijyq
./deploy.sh                                # install vagy upgrade
helm list -n c3ijyq
helm status webapp -n c3ijyq
helm get values webapp -n c3ijyq
helm history webapp -n c3ijyq
helm uninstall webapp -n c3ijyq
```

A `deploy.sh` ellenőrzi a Helmet, a release létezése alapján `helm install` (`--create-namespace`) vagy `helm upgrade` parancsot futtat (`--wait`), majd kiírja az állapotot.

### A–B: validálás és renderelés

![](screenshots/41-helm-lint.png)

A `helm template` kimenete: [`screenshots/41b-helm-template-output.txt`](screenshots/41b-helm-template-output.txt)

### C: telepítés

Előtte a `kubectl`-lel létrehozott erőforrások törlése (`kubectl delete -f k8s/`).

![](screenshots/42-helm-cleanup-1.png)
![](screenshots/43-helm-cleanup-2.png)
![](screenshots/44-helm-install-1.png)
![](screenshots/45-helm-install-2.png)
![](screenshots/46-helm-install-message.png)

### D: a release vizsgálata

![](screenshots/47-helm-list-status-values.png)
![](screenshots/48-helm-values-all.png)

### E: konfiguráció módosítása és upgrade

`values.yaml`: `python.image.tag: "2.0"`, `loadGenerator.config: 10 / 1 / 1`. A `checksum/config` annotáció miatt a load generator `rollout restart` nélkül, az új értékekkel indult újra.

![](screenshots/49-helm-upgrade-1.png)
![](screenshots/50-helm-upgrade-2.png)
![](screenshots/51-helm-history.png)
![](screenshots/52-helm-upgrade-loadgen-log.png)

### F: eltávolítás és újratelepítés

A `helm uninstall` törli a release mind a 8 erőforrását, a hozzájuk tartozó ReplicaSeteket és Podokat, valamint a release Secretjeit. **A namespace megmarad**, mert nem része a release-nek (és a cowsay is érintetlen). Az alkalmazás a `./deploy.sh` paranccsal újratelepíthető.

![](screenshots/53-helm-uninstall.png)
![](screenshots/54-helm-uninstall-secrets-ns.png)
![](screenshots/55-helm-reinstall-1.png)
![](screenshots/56-helm-reinstall-2.png)

Az újratelepítéskor egyetlen `502 Bad Gateway` válasz jött (15:24:16): az nginx már futott, de a backend Podok még nem voltak ready-k.

## 10. Test results

| # | Teszt | Eredmény | Bizonyíték |
|---|---|---|---|
| 1 | Frontend elérése | ✅ HTML oldal | [14](screenshots/14-nginx-frontend-curl.png) |
| 2 | `/api/message` | ✅ JSON | [39](screenshots/39-update-message-v2.png), [46](screenshots/46-helm-install-message.png) |
| 3 | `/api/info` többször | ✅ különböző hostname-ek | [05](screenshots/05-python-hostnames.png) |
| 4 | `/api/compute` | ✅ `exec=10.0s` a load generator naplójában | [22](screenshots/22-hpa-B-scaled-to-5.png) |
| 5 | Backend replikák | ✅ 2 Pod | [04](screenshots/04-python-apply-pods-endpoints.png) |
| 6 | Erőforrás-metrikák | ✅ `kubectl top` | [20](screenshots/20-hpa-A-pods-top.png) |
| 7 | Terhelés növelése | ✅ CPU 270–430% | [22](screenshots/22-hpa-B-scaled-to-5.png) |
| 8 | HPA felskálázás | ✅ 2 → 5 | [23](screenshots/23-hpa-B-describe.png), [24](screenshots/24-hpa-B-events.png) |
| 9 | Terhelés csökkentése | ✅ 5 → 2 | [27](screenshots/27-hpa-C-back-to-2.png) |
| 10 | Python Pod törlése | ✅ új Pod, kiesés nélkül | [29](screenshots/29-fault-python-curl.png), [30](screenshots/30-fault-python-new-pod.png) |
| 11 | Nginx Pod törlése | ✅ új Pod, kb. 8 s kiesés | [32](screenshots/32-fault-nginx-delete.png), [33](screenshots/33-fault-nginx-curl.png) |
| 12 | ConfigMap módosítása | ✅ új HTML, új load-generator értékek | [35](screenshots/35-update-nginx-configmap.png), [52](screenshots/52-helm-upgrade-loadgen-log.png) |
| 13 | Python image frissítése | ✅ rolling update 1.0 → 2.0 | [38](screenshots/38-update-rolling.png), [40](screenshots/40-update-rollout-history.png) |
| 14 | Helm install | ✅ `REVISION 1` | [44](screenshots/44-helm-install-1.png) |
| 15 | Helm upgrade | ✅ `REVISION 2` | [49](screenshots/49-helm-upgrade-1.png), [51](screenshots/51-helm-history.png) |
| 16 | Helm uninstall | ✅ release törölve, namespace megmaradt | [53](screenshots/53-helm-uninstall.png), [54](screenshots/54-helm-uninstall-secrets-ns.png) |
