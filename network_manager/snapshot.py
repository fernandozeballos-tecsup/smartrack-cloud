from network_manager.vlan_manager import get_vlans
from network_manager.cisco_api import get_interfaces


def capture_state(action, target):

    if action in {
        "CREATE_VLAN",
        "DELETE_VLAN",
        "RENAME_VLAN"
    }:
        vlan_id = int(target)

        vlan = next(
            (v for v in get_vlans()
             if v["id"] == vlan_id),
            None
        )

        return {
            "exists": vlan is not None,
            "vlan": vlan
        }

    if action in {"SHUTDOWN", "NO_SHUTDOWN"}:

        port = next(
            (p for p in get_interfaces()
             if p["name"] == target),
            None
        )

        return {
            "port": target,
            "exists": port is not None,
            "enabled": (
                port.get("enabled")
                if port else None
            )
        }

    if action == "ASSIGN_VLAN":

        memberships = [
            {
                "id": v["id"],
                "name": v["name"]
            }
            for v in get_vlans()
            if target in v["ports"]
        ]

        return {
            "port": target,
            "vlans": memberships
        }

    return None
