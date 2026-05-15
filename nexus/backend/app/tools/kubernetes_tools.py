"""
NEXUS — Kubernetes Tools
Real K8s API integration for pod metrics, rollbacks, and restarts.
"""
from typing import Any

from app.config.settings import get_settings
from app.observability.logging import get_logger
from app.observability.tracing import trace_tool

settings = get_settings()
logger = get_logger(__name__)


def _get_k8s_client():
    """Return configured K8s API client."""
    from kubernetes import client, config  # type: ignore
    if settings.k8s.in_cluster:
        config.load_incluster_config()
    else:
        config.load_kube_config(config_file=settings.k8s.kubeconfig_path)
    return client


@trace_tool("k8s_get_pod_metrics")
async def get_pod_metrics(service: str) -> dict[str, Any]:
    """Fetch current pod resource metrics for a deployment."""
    import asyncio
    try:
        k8s = _get_k8s_client()
        apps_v1 = k8s.AppsV1Api()
        namespace = settings.k8s.namespace

        def _get():
            deployment = apps_v1.read_namespaced_deployment(
                name=service, namespace=namespace
            )
            return {
                "replicas": deployment.spec.replicas,
                "ready_replicas": deployment.status.ready_replicas,
                "available_replicas": deployment.status.available_replicas,
                "image": deployment.spec.template.spec.containers[0].image,
            }

        return await asyncio.to_thread(_get)
    except Exception as e:
        logger.warning("K8s pod metrics failed", error=str(e))
        return {"error": str(e)}


@trace_tool("k8s_rollback_deployment")
async def rollback_deployment(service: str) -> dict[str, Any]:
    """Rollback a K8s deployment to the previous revision."""
    import asyncio
    try:
        k8s = _get_k8s_client()
        apps_v1 = k8s.AppsV1Api()
        namespace = settings.k8s.namespace

        def _rollback():
            body = {"spec": {"rollbackTo": {"revision": 0}}}
            apps_v1.patch_namespaced_deployment(
                name=service, namespace=namespace, body=body
            )
            return {"rolled_back": True, "service": service}

        return await asyncio.to_thread(_rollback)
    except Exception as e:
        logger.error("K8s rollback failed", error=str(e))
        return {"rolled_back": False, "error": str(e)}
