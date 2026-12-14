import os
from dotenv import load_dotenv
load_dotenv()

DB_CONFIG = {
    "host": "10.42.0.1",
    "port": 5432,
    "database": "netops_db",
    "user": "netops_user",
    "password": os.environ.get("DB_PASSWORD")
}

RESEAUX_A_SCANNER = [
    {"vlan": "Lien-Edge-Core", "plage": "10.0.0.0/30"},
    {"vlan": "VLAN10-Users", "plage": "172.16.10.0/24"},
    {"vlan": "VLAN20-Servers", "plage": "192.168.20.0/24"},
    {"vlan": "VLAN99-Management", "plage": "192.168.99.0/24"},
]

SNMP_COMMUNITY = "public"
SNMP_PORT = 161
SNMP_TIMEOUT = 0.5
