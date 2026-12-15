#!/usr/bin/env bash
# Telepíti vagy frissíti a teljes alkalmazást Helmmel.
# Használat: ./deploy.sh [további helm kapcsolók, pl. --set python.image.tag=2.0]
set -euo pipefail

RELEASE="webapp"
NAMESPACE="c3ijyq"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHART_DIR="${SCRIPT_DIR}/helm/webapp"

# 1. Telepítve van-e a Helm?
if ! command -v helm >/dev/null 2>&1; then
  echo "HIBA: a helm nincs telepítve. Lásd: https://helm.sh/docs/intro/install/" >&2
  exit 1
fi
echo "Helm: $(helm version --short)"

# 2-3. Install, ha még nincs release; upgrade, ha már létezik
if helm status "$RELEASE" --namespace "$NAMESPACE" >/dev/null 2>&1; then
  echo ">>> A(z) '$RELEASE' release már létezik: UPGRADE"
  helm upgrade "$RELEASE" "$CHART_DIR" \
    --namespace "$NAMESPACE" \
    --wait --timeout 5m "$@"
else
  echo ">>> A(z) '$RELEASE' release még nem létezik: INSTALL"
  helm install "$RELEASE" "$CHART_DIR" \
    --namespace "$NAMESPACE" --create-namespace \
    --wait --timeout 5m "$@"
fi

# 5. Állapot
echo
helm status "$RELEASE" --namespace "$NAMESPACE"
echo
kubectl get deploy,svc,hpa,pods -n "$NAMESPACE"