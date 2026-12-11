import re

from network_manager.cisco_api import get_data

VLAN_CONFIG = "Cisco-IOS-XE-native:native/vlan"
VLAN_OPER = "Cisco-IOS-XE-vlan-oper:vlans"


def get_vlans():
    data = get_data(VLAN_OPER)

    vlans = data.get(
        "Cisco-IOS-XE-vlan-oper:vlans", {}
    ).get("vlan", [])

    result = []

    for vlan in vlans:
        result.append({
            "id": vlan["id"],
            "name": vlan.get("name", ""),
            "status": vlan.get("status", "unknown"),
            "ports": [
                item["interface"]
                for item in vlan.get("vlan-interfaces", [])
            ]
        })

    return sorted(result, key=lambda x: x["id"])


def get_vlan_config():
    return get_data(VLAN_CONFIG)

from network_manager.cisco_api import write_data

TEST_VLANS = set(range(2, 4095)) - {1002, 1003, 1004, 1005}

def create_vlan(vlan_id, name):
    if vlan_id not in TEST_VLANS:
        raise ValueError("VLAN fuera del rango de pruebas")

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
        raise ValueError(
            "Nombre invalido. Usa letras, numeros, "
            "guiones o guiones bajos, sin espacios."
        )

    if any(v["id"] == vlan_id for v in get_vlans()):
        raise ValueError("La VLAN ya existe")

    payload = {
        "Cisco-IOS-XE-vlan:vlan-list": [
            {
                "id": vlan_id,
                "name": name
            }
        ]
    }

    result = write_data("POST", VLAN_CONFIG, payload)

    if not any(
        v["id"] == vlan_id and v["name"] == name
        for v in get_vlans()
    ):
        raise RuntimeError("Creacion no verificada")

    return result


def delete_vlan(vlan_id):
    if vlan_id not in TEST_VLANS:
        raise ValueError("VLAN protegida")

    if vlan_id in {1, 99, 999}:
        raise ValueError("VLAN de infraestructura protegida")
    vlan = next(
        (v for v in get_vlans() if v["id"] == vlan_id),
        None
    )

    if vlan is None:
        raise ValueError("La VLAN no existe")

    if vlan["ports"]:
        raise ValueError("La VLAN tiene puertos asignados")

    endpoint = (
        f"{VLAN_CONFIG}/"
        f"Cisco-IOS-XE-vlan:vlan-list={vlan_id}"
    )

    result = write_data("DELETE", endpoint)

    if any(v["id"] == vlan_id for v in get_vlans()):
        raise RuntimeError("Eliminacion no verificada")

    return result
