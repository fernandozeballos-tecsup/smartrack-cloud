import re
from urllib.parse import quote

from network_manager.cisco_api import (
    get_interfaces,
    get_interface_states,
    write_data
)

# Puertos protegidos: cámbialos si quieres
PROTECTED_PORTS = {
    "GigabitEthernet1/0/1",   # trunk conectado
    "GigabitEthernet1/0/24",  # conectado
    "Ap1/0/1"                 # app-hosting
}

PORT_PATTERN = re.compile(
    r"^GigabitEthernet1/(0/(?:[1-9]|1[0-9]|2[0-4])|1/[1-4])$"
)

def is_allowed_port(port: str) -> bool:
    return bool(PORT_PATTERN.match(port)) and port not in PROTECTED_PORTS

def change_port_state(port, enabled):
    if not is_allowed_port(port):
        raise ValueError("Puerto protegido o no permitido")

    endpoint = (
        "ietf-interfaces:interfaces/interface="
        + quote(port, safe="")
    )

    payload = {
        "ietf-interfaces:interface": {
            "name": port,
            "enabled": enabled
        }
    }

    result = write_data("PATCH", endpoint, payload)

    updated = next(
        (p for p in get_interfaces() if p["name"] == port),
        None
    )

    if updated is None or updated.get("enabled") != enabled:
        raise RuntimeError("Cambio no verificado")

    return result

def get_allowed_ports():
    interfaces = get_interfaces()

    return [
        i["name"] for i in interfaces
        if is_allowed_port(i["name"])
    ]

from network_manager.cisco_api import get_data
from network_manager.vlan_manager import get_vlans


def assign_port_vlan(port, vlan_id):
    if not is_allowed_port(port):
        raise ValueError("Puerto protegido o no permitido")

    if not port.startswith("GigabitEthernet1/0/"):
        raise ValueError("Solo se permiten puertos de acceso")

    vlans = get_vlans()

    if not any(
        v["id"] == vlan_id and v["status"] == "active"
        for v in vlans
    ):
        raise ValueError("La VLAN no existe o no esta activa")

    states = get_interface_states()

    state = next(
        (p for p in states if p["name"] == port),
        None
    )

    if not state or state.get("oper-status") not in (
        "down", "lower-layer-down"
    ):
        raise ValueError("Utiliza un puerto libre de laboratorio")

    number = port.replace("GigabitEthernet", "")

    endpoint = (
        "Cisco-IOS-XE-native:native/interface/"
        "GigabitEthernet=" + quote(number, safe="")
    )

    payload = {
        "Cisco-IOS-XE-native:GigabitEthernet": [
            {
                "name": number,
                "switchport-config": {
                    "switchport": {
                        "Cisco-IOS-XE-switch:mode": {
                            "access": {}
                        },
                        "Cisco-IOS-XE-switch:access": {
                            "vlan": {
                                "vlan": vlan_id
                            }
                        }
                    }
                }
            }
        ]
    }

    result = write_data("PATCH", endpoint, payload)

    updated = get_vlans()

    verified = any(
        v["id"] == vlan_id and port in v["ports"]
        for v in updated
    )

    if not verified:
        raise RuntimeError(
            "Asignacion no verificada; revisar el switch"
        )

    return {
        **result,
        "port": port,
        "vlan": vlan_id,
        "mode": "access",
        "verified": True
    }
