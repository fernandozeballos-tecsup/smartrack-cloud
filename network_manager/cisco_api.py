
import os
import requests
from dotenv import load_dotenv

load_dotenv()

SWITCH_HOST = os.getenv("SWITCH_HOST")
SWITCH_USER = os.getenv("SWITCH_USER")
SWITCH_PASSWORD = os.getenv("SWITCH_PASSWORD")

VERIFY_SSL = os.getenv(
    "SWITCH_VERIFY_SSL", "true"
).lower() == "true"

BASE_URL = f"https://{SWITCH_HOST}/restconf/data"

HEADERS = {
    "Accept": "application/yang-data+json"
}


def get_data(endpoint):
    response = requests.get(
        f"{BASE_URL}/{endpoint}",
        auth=(SWITCH_USER, SWITCH_PASSWORD),
        headers=HEADERS,
        verify=VERIFY_SSL,
        timeout=10,
        allow_redirects=False
    )

    response.raise_for_status()
    return response.json()


def get_interfaces():
    data = get_data("ietf-interfaces:interfaces")

    return data.get(
        "ietf-interfaces:interfaces", {}
    ).get("interface", [])


def get_interface_states():
    data = get_data("ietf-interfaces:interfaces-state")

    return data.get(
        "ietf-interfaces:interfaces-state", {}
    ).get("interface", [])

def write_data(method, endpoint, payload=None):
    headers = {
        "Accept": "application/yang-data+json",
        "Content-Type": "application/yang-data+json"
    }

    response = requests.request(
        method=method,
        url=f"{BASE_URL}/{endpoint}",
        auth=(SWITCH_USER, SWITCH_PASSWORD),
        headers=headers,
        json=payload,
        verify=VERIFY_SSL,
        timeout=15,
        allow_redirects=False
    )

    response.raise_for_status()

    if response.status_code not in (200, 201, 204):
        raise RuntimeError("Respuesta RESTCONF inesperada")

    return {
        "http_status": response.status_code,
        "success": True
    }
