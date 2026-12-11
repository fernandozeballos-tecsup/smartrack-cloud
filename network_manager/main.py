from network_manager.snapshot import capture_state

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pathlib import Path
import requests
import re

from network_manager.cisco_api import (
    get_interfaces,
    get_interface_states
)

app = FastAPI(
    title="SmartRack Network Manager",
    version="1.0.0"
)

ROOT = Path(__file__).resolve().parent.parent


@app.get("/")
def dashboard():
    return FileResponse(
        ROOT / "network_gui/templates/index.html"
    )


@app.get("/api/interfaces")
def interfaces():
    try:
        ports = get_interfaces()

        ports.sort(
            key=lambda item: [
                int(x) if x.isdigit() else x
                for x in re.split(r"(\d+)", item["name"])
            ]
        )

        return {
            "status": "connected",
            "total": len(ports),
            "interfaces": ports
        }

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="No se pudo consultar el switch"
        )


@app.get("/api/interfaces/state")
def interface_states():
    try:
        return get_interface_states()

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Estado operativo no disponible"
        )

from network_manager.vlan_manager import (
    get_vlans,
    get_vlan_config
)

from network_manager.audit import (
    log_event,
    get_events
)


@app.get("/api/vlans")
def list_vlans():
    try:
        return get_vlans()
    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Error consultando VLAN"
        )


@app.get("/api/vlans/config")
def vlan_configuration():
    try:
        return get_vlan_config()
    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Error consultando configuracion"
        )


@app.get("/api/events")
def events():
    return get_events()

from pydantic import BaseModel, StrictBool
from threading import Lock

from network_manager.vlan_manager import (
    create_vlan,
    delete_vlan
)
from network_manager.port_manager import change_port_state

operation_lock = Lock()


class VlanRequest(BaseModel):
    id: int
    name: str


class PortStateRequest(BaseModel):
    enabled: StrictBool



from uuid import uuid4


def execute_operation(action, target, function, requested=None, user=None):
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Usuario no autenticado"
        )

    with operation_lock:
        operation_id = str(uuid4())

        try:
            before = capture_state(action, target)
        except Exception:
            raise HTTPException(
                status_code=502,
                detail="No se pudo obtener la configuracion anterior"
            )

        try:
            log_event(
                action,
                target,
                "PENDING",
                {"requested": requested},
                operation_id=operation_id,
                user=user,
                before=before
            )
        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Auditoria no disponible; cambio cancelado"
            )

        try:
            result = function()

        except ValueError as error:
            log_event(
                action,
                target,
                "REJECTED",
                {
                    "error": str(error),
                    "requested": requested
                },
                operation_id=operation_id,
                user=user,
                before=before
            )

            raise HTTPException(
                status_code=400,
                detail=str(error)
            )

        except Exception as error:
            log_event(
                action,
                target,
                "ERROR",
                {
                    "type": type(error).__name__,
                    "requested": requested
                },
                operation_id=operation_id,
                user=user,
                before=before
            )

            raise HTTPException(
                status_code=502,
                detail="Operacion fallida o no verificada"
            )

        try:
            after = capture_state(action, target)
        except Exception:
            after = None

        try:
            log_event(
                action,
                target,
                "SUCCESS" if after is not None else "UNVERIFIED",
                {
                    **result,
                    "requested": requested,
                    "snapshot_verified": after is not None
                },
                operation_id=operation_id,
                user=user,
                before=before,
                after=after
            )

        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Cambio ejecutado; fallo la auditoria. Verificar switch."
            )

        if after is None:
            raise HTTPException(
                status_code=502,
                detail="Cambio ejecutado; captura posterior no disponible"
            )

        return result


@app.post("/api/vlans")
def add_vlan(data: VlanRequest, request: Request):
    return execute_operation(
        "CREATE_VLAN",
        data.id,
        lambda: create_vlan(data.id, data.name),
        requested={"id": data.id, "name": data.name},
        user=request.headers.get("X-Usuario")
    )


@app.delete("/api/vlans/{vlan_id}")
def remove_vlan(vlan_id: int, request: Request):
    return execute_operation(
        "DELETE_VLAN",
        vlan_id,
        lambda: delete_vlan(vlan_id),
        user=request.headers.get("X-Usuario")
    )


@app.patch("/api/ports/{port:path}/state")
def update_port(port: str, data: PortStateRequest, request: Request):
    action = "NO_SHUTDOWN" if data.enabled else "SHUTDOWN"

    return execute_operation(
        action,
        port,
        lambda: change_port_state(port, data.enabled),
        requested={"enabled": data.enabled},
        user=request.headers.get("X-Usuario")
    )

from network_manager.port_manager import assign_port_vlan
from pydantic import StrictInt


class PortVlanRequest(BaseModel):
    vlan_id: StrictInt


@app.patch("/api/ports/{port:path}/vlan")
def update_port_vlan(port: str, data: PortVlanRequest, request: Request):
    return execute_operation(
        "ASSIGN_VLAN",
        port,
        lambda: assign_port_vlan(port, data.vlan_id),
        requested={"vlan_id": data.vlan_id},
        user=request.headers.get("X-Usuario")
    )
