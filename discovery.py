import nmap
import asyncio
from pysnmp.hlapi.v3arch.asyncio import (
    get_cmd, SnmpEngine, CommunityData, UdpTransportTarget,
    ContextData, ObjectType, ObjectIdentity
)
from config import RESEAUX_A_SCANNER, SNMP_COMMUNITY, SNMP_PORT, SNMP_TIMEOUT


def scanner_plage(plage_ip):
    scanner = nmap.PortScanner()
    print(f"  Scan en cours sur {plage_ip} ...")
    scanner.scan(hosts=plage_ip, arguments="-sn")

    hotes_actifs = []
    for host in scanner.all_hosts():
        if scanner[host].state() == "up":
            mac = scanner[host]["addresses"].get("mac", None)
            vendor_dict = scanner[host].get("vendor", {})
            constructeur = vendor_dict.get(mac, None) if mac else None

            hotes_actifs.append({
                "adresse_ip": host,
                "adresse_mac": mac,
                "constructeur": constructeur,
            })
    return hotes_actifs


async def _interroger_snmp_async(ip):
    try:
        errorIndication, errorStatus, errorIndex, varBinds = await get_cmd(
            SnmpEngine(),
            CommunityData(SNMP_COMMUNITY),
            await UdpTransportTarget.create((ip, SNMP_PORT), timeout=SNMP_TIMEOUT, retries=0),
            ContextData(),
            ObjectType(ObjectIdentity("1.3.6.1.2.1.1.1.0"))
        )
        if errorIndication or errorStatus:
            return ip, None
        for varBind in varBinds:
            return ip, str(varBind[1])
    except Exception:
        return ip, None
    return ip, None


async def _interroger_snmp_tous(ips):
    """Interroge tous les hôtes en SNMP EN PARALLÈLE (optimisation vitesse)."""
    taches = [_interroger_snmp_async(ip) for ip in ips]
    resultats = await asyncio.gather(*taches)
    return dict(resultats)


def determiner_nom_equipement(adresse_ip):
    """Associe une IP connue à son nom exact de nœud dans GNS3 (convention rôle-fonction-numéro)."""
    mapping = {
        "10.0.0.1": "RTR-EDGE-01",
        "10.0.0.2": "RTR-CORE-01",
        "172.16.10.1": "RTR-CORE-01",
        "192.168.20.1": "RTR-CORE-01",
        "192.168.99.1": "RTR-CORE-01",
        "172.16.10.2": "SW-ACCESS-USERS",
        "192.168.99.2": "SW-ACCESS-SRV",
        "172.16.10.11": "PC-USER-01",
        "172.16.10.12": "PC-USER-02",
        "192.168.20.10": "SRV-APP-01",
        "192.168.99.10": "SRV-MGMT-NETOPS",
    }
    return mapping.get(adresse_ip, "Inconnu")


def determiner_type_equipement(sys_descr, vlan, adresse_ip=None, nom_equipement=None):
    # Priorité 1 : le nom de l'équipement (fiable, basé sur le mapping IP->nom)
    if nom_equipement:
        if nom_equipement.startswith("RTR-"):
            return "Routeur"
        if nom_equipement.startswith("SW-"):
            return "Switch"
        if nom_equipement.startswith("SRV-MGMT"):
            return "Serveur d'administration"
        if nom_equipement.startswith("SRV-"):
            return "Serveur"
        if nom_equipement.startswith("PC-"):
            return "Poste utilisateur"

    # Priorité 2 : heuristiques existantes (fallback pour équipements inconnus)
    if sys_descr:
        descr_lower = sys_descr.lower()
        if "vyos" in descr_lower:
            return "Routeur"
        if "cisco ios" in descr_lower or "c3725" in descr_lower:
            return "Switch"
        if "ubuntu" in descr_lower or "linux" in descr_lower:
            if "Management" in vlan:
                return "Serveur d'administration"
            return "Serveur"
    if adresse_ip and adresse_ip.endswith(".1"):
        return "Routeur"
    if adresse_ip and adresse_ip.endswith(".2"):
        return "Switch (probable, SNMP indisponible)"
    if "Users" in vlan:
        return "Poste utilisateur"
    return "Inconnu"


def decouvrir_tous_les_reseaux(ip_range=None, use_snmp=True, use_nmap=True):
    from database import lister_reseaux
    tous_les_equipements = []

    if ip_range:
        reseaux = [{"vlan": "Manuel", "plage": ip_range}]
    else:
        db_reseaux = lister_reseaux()
        if db_reseaux:
            reseaux = [{"vlan": r[1], "plage": r[2]} for r in db_reseaux]
        else:
            reseaux = RESEAUX_A_SCANNER

    for reseau in reseaux:
        vlan = reseau["vlan"]
        plage = reseau["plage"]
        print(f"\n=== Scan du {vlan} ({plage}) ===")

        if use_nmap:
            hotes = scanner_plage(plage)
        else:
            # Sans nmap : ping simple via socket
            import ipaddress, socket
            hotes = []
            try:
                for ip in ipaddress.IPv4Network(plage, strict=False).hosts():
                    ip_str = str(ip)
                    try:
                        socket.setdefaulttimeout(0.5)
                        socket.gethostbyaddr(ip_str)
                        hotes.append({"adresse_ip": ip_str, "adresse_mac": None, "constructeur": None})
                    except Exception:
                        pass
            except Exception:
                pass

        print(f"  {len(hotes)} hôte(s) actif(s) trouvé(s)")

        for hote in hotes:
            hote["vlan"] = vlan
            tous_les_equipements.append(hote)

    if use_snmp and tous_les_equipements:
        print("\nInterrogation SNMP (parallèle) de tous les hôtes détectés...")
        ips = [eq["adresse_ip"] for eq in tous_les_equipements]
        resultats_snmp = asyncio.run(_interroger_snmp_tous(ips))
    else:
        resultats_snmp = {}

    for eq in tous_les_equipements:
        ip = eq["adresse_ip"]
        sys_descr = resultats_snmp.get(ip) if use_snmp else None
        eq["systeme_exploitation"] = sys_descr
        eq["nom_equipement"] = determiner_nom_equipement(ip)
        eq["type_equipement"] = determiner_type_equipement(sys_descr, eq["vlan"], ip, eq["nom_equipement"])
        eq["statut"] = "actif"

    return tous_les_equipements
