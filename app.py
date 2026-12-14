from flask import Flask, render_template, redirect, url_for, flash, request, session, send_from_directory, Response, jsonify
import os
from dotenv import load_dotenv
load_dotenv()
from functools import wraps
import time
import requests
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from database import lister_equipements, inserer_ou_maj_equipement, marquer_inactifs, verifier_utilisateur, enregistrer_scan, lister_historique_scans, lister_reseaux, ajouter_reseau, supprimer_reseau, get_compteur, increment_compteur, get_tous_compteurs
from discovery import decouvrir_tous_les_reseaux
from ansible_runner import lancer_backup, lancer_backup_pc, lancer_rollback, lister_backups, BACKUPS_DIR

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY")

SCANS_TOTAL = Counter('netops_scans_total', 'Nombre total de scans réseau lancés')
BACKUPS_TOTAL = Counter('netops_backups_total', 'Nombre total de backups lancés', ['statut', 'equipement'])
BACKUP_ECHEC_TIMESTAMP = Gauge('netops_dernier_backup_echec_timestamp', 'Timestamp du dernier backup en echec', ['equipement'])
ROLLBACK_ECHEC_TIMESTAMP = Gauge('netops_dernier_rollback_echec_timestamp', 'Timestamp du dernier rollback en echec', ['equipement'])
ROLLBACKS_TOTAL = Counter('netops_rollbacks_total', 'Nombre total de rollbacks lancés', ['statut'])
BACKUP_DURATION = Histogram('netops_backup_duration_seconds', 'Durée des opérations de backup')
EQUIPEMENTS_ACTIFS = Gauge('netops_equipements_actifs', 'Nombre d\'équipements actifs')
EQUIPEMENTS_INACTIFS = Gauge('netops_equipements_inactifs', 'Nombre d\'équipements inactifs')

def init_compteurs_depuis_bd():
    try:
        compteurs = get_tous_compteurs()
        for _ in range(int(compteurs.get('scans_total', 0))):
            SCANS_TOTAL.inc()
        for _ in range(int(compteurs.get('backups_succes', 0))):
            BACKUPS_TOTAL.labels(statut='succes', equipement='init').inc()
        for _ in range(int(compteurs.get('backups_echec', 0))):
            BACKUPS_TOTAL.labels(statut='echec', equipement='init').inc()
        for _ in range(int(compteurs.get('rollbacks_succes', 0))):
            ROLLBACKS_TOTAL.labels(statut='succes').inc()
        for _ in range(int(compteurs.get('rollbacks_echec', 0))):
            ROLLBACKS_TOTAL.labels(statut='echec').inc()
        print("[OK] Compteurs Prometheus restaurés depuis la BD")
    except Exception as e:
        print(f"[WARN] Impossible de restaurer les compteurs: {e}")


ALERTMANAGER_URL = "http://alertmanager-service.monitoring.svc.cluster.local:9093"
GRAFANA_URL = "http://192.168.99.10:30030/d/cfuf0g6cbhxq8c/netops-e28094-vue-d-ensemble?orgId=1"
PROMETHEUS_URL = "http://prometheus-service.monitoring.svc.cluster.local:9090"


def get_alertes_actives():
    try:
        resp = requests.get(f"{ALERTMANAGER_URL}/api/v2/alerts", timeout=3)
        resp.raise_for_status()
        alertes = resp.json()
        return [a for a in alertes if a.get("status", {}).get("state") == "active"]
    except requests.exceptions.RequestException:
        return []


def get_activites_recentes():
    activites = []
    try:
        import glob, datetime
        backups_dir = "/app/ansible/backups"
        fichiers = sorted(glob.glob(f"{backups_dir}/*.conf"), key=os.path.getmtime, reverse=True)
        for f in fichiers[:5]:
            nom = os.path.basename(f)
            host = nom.split("_")[0].upper()
            dt = datetime.datetime.fromtimestamp(os.path.getmtime(f))
            heure = dt.strftime("%H:%M")
            activites.append({"type": "ok", "texte": f"Backup completed for {host}", "temps": f"Today {heure}"})
    except Exception:
        pass
    activites.append({"type": "info", "texte": f"User admin logged in", "temps": "Today"})
    return activites


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if verifier_utilisateur(username, password):
            session["username"] = username
            return redirect(url_for("index"))
        flash("Identifiants incorrects.")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))


def prom_query_simple(promql):
    try:
        resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": promql}, timeout=3)
        data = resp.json()
        if data.get("status") == "success" and data["data"]["result"]:
            return int(float(data["data"]["result"][0]["value"][1]))
    except Exception:
        pass
    return 0

@app.route("/")
@login_required
def index():
    equipements = lister_equipements()
    alertes = get_alertes_actives()
    activites = get_activites_recentes()
    total = len(equipements)
    nb_actifs = sum(1 for eq in equipements if eq[6] == 'actif')
    nb_inactifs = total - nb_actifs
    uptime_pct = round((nb_actifs / total) * 100, 1) if total > 0 else 0
    nb_backups = len(__import__('glob').glob('/app/ansible/backups/*.conf'))
    return render_template(
        "tableau_de_bord.html",
        equipements=equipements,
        alertes=alertes,
        activites=activites,
        grafana_url=GRAFANA_URL,
        username=session["username"],
        total=total,
        nb_actifs=nb_actifs,
        nb_inactifs=nb_inactifs,
        uptime_pct=uptime_pct,
        nb_backups=nb_backups,
    )



@app.route("/decouverte/reseaux/ajouter", methods=["POST"])
@login_required
def ajouter_reseau_scan():
    nom_vlan = request.form.get("nom_vlan", "").strip()
    plage_cidr = request.form.get("plage_cidr", "").strip()
    if nom_vlan and plage_cidr:
        ajouter_reseau(nom_vlan, plage_cidr)
        flash(f"Plage {plage_cidr} ajoutée.")
    else:
        flash("Nom VLAN et plage CIDR requis.")
    return redirect(url_for("discovery"))

@app.route("/decouverte/reseaux/supprimer/<int:reseau_id>", methods=["POST"])
@login_required
def supprimer_reseau_scan(reseau_id):
    supprimer_reseau(reseau_id)
    flash("Plage supprimée.")
    return redirect(url_for("discovery"))
@app.route("/decouverte/scan", methods=["POST"])
@login_required
def scan():
    SCANS_TOTAL.inc()
    increment_compteur("scans_total")
    ip_range = request.form.get("ip_range", "").strip() or None
    use_snmp = request.form.get("snmp") == "on"
    use_nmap = True  # Nmap toujours actif
    equipements = decouvrir_tous_les_reseaux(ip_range=ip_range, use_snmp=use_snmp, use_nmap=use_nmap)
    ips_detectees = []
    for eq in equipements:
        inserer_ou_maj_equipement(eq)
        ips_detectees.append(eq["adresse_ip"])
    marquer_inactifs(ips_detectees)

    tous_les_equipements = lister_equipements()
    nb_actifs = sum(1 for eq in tous_les_equipements if eq[6] == 'actif')
    nb_inactifs = sum(1 for eq in tous_les_equipements if eq[6] == 'inactif')
    enregistrer_scan(len(tous_les_equipements), nb_actifs, nb_inactifs)

    # Stocker les IPs trouvées pour filtrer l'affichage
    scan_type = request.form.get("scan_type", "custom")
    if scan_type == "full":
        # Scan complet : afficher tous les équipements sans filtre
        session.pop("last_scan_ips", None)
        session.pop("last_scan_range", None)
    else:
        session["last_scan_ips"] = ips_detectees
        if ip_range:
            session["last_scan_range"] = ip_range
        else:
            session.pop("last_scan_range", None)

    tous = lister_equipements()
    ips_set = set(ips_detectees)
    if scan_type == 'full':
        nb = len(tous)
    else:
        nb = sum(1 for eq in tous if any(ip in ips_set for ip in eq[2]))
    if ip_range:
        msg = f"{nb} équipement(s) détecté(s) sur la plage {ip_range}"
    else:
        msg = f"{nb} équipement(s) détecté(s)"
    flash(msg)
    return redirect(url_for("discovery"))


@app.route("/topologie")
@login_required
def network_map():
    equipements = lister_equipements()
    alertes = get_alertes_actives()
    statut_par_nom = {}
    for eq in equipements:
        nom = eq[0]
        if nom not in statut_par_nom:
            statut_par_nom[nom] = eq[6]
        elif eq[6] == 'actif':
            statut_par_nom[nom] = 'actif'
    total = len(equipements)
    nb_actifs = sum(1 for eq in equipements if eq[6] == 'actif')
    nb_liens = 7  # liens physiques fixes dans la topologie GNS3
    vlans = sorted(set(v for eq in equipements for v in eq[3] if v and 'Lien' not in v and 'lien' not in v))
    return render_template(
        "topologie.html",
        statut=statut_par_nom,
        alertes=alertes,
        grafana_url=GRAFANA_URL,
        username=session["username"],
        equipements=equipements,
        total=total,
        nb_actifs=nb_actifs,
        nb_liens=nb_liens,
        vlans=vlans
    )


@app.route("/alertes")
@login_required
def alerts():
    alertes = get_alertes_actives()
    derniere_maj = __import__('datetime').datetime.now().strftime('%H:%M')
    return render_template(
        "alertes.html",
        alertes=alertes,
        derniere_maj=derniere_maj,
        grafana_url=GRAFANA_URL,
        username=session["username"]
    )


@app.route("/configurations")
@login_required
def automation():
    import glob
    equipements = lister_equipements()
    alertes = get_alertes_actives()

    def prom_query(promql):
        try:
            resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": promql}, timeout=3)
            data = resp.json()
            if data.get("status") == "success" and data["data"]["result"]:
                return int(float(data["data"]["result"][0]["value"][1]))
        except Exception:
            pass
        return 0

    nb_backups_ok = prom_query('sum(netops_backups_total{statut="succes"})')
    nb_backups_ko = prom_query('sum(netops_backups_total{statut="echec"})')
    nb_rollbacks_ok = prom_query('netops_rollbacks_total{statut="succes"}')
    nb_scans = prom_query('netops_scans_total')

    playbooks_dir = "/app/ansible/playbooks"
    playbooks = sorted(os.path.basename(p) for p in glob.glob(f"{playbooks_dir}/*.yml"))

    backups_dir = "/app/ansible/backups"
    fichiers = sorted(glob.glob(f"{backups_dir}/*.conf"), key=os.path.getmtime, reverse=True)
    dernier_backup = None
    if fichiers:
        f = fichiers[0]
        dernier_backup = {
            "nom": os.path.basename(f),
            "date": __import__('datetime').datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d %H:%M:%S')
        }

    return render_template(
        "configurations.html",
        alertes=alertes,
        nb_backups_ok=nb_backups_ok,
        nb_backups_ko=nb_backups_ko,
        nb_rollbacks_ok=nb_rollbacks_ok,
        nb_scans=nb_scans,
        dernier_backup=dernier_backup,
        nb_backups_total=len(fichiers),
        playbooks=playbooks,
        equipements=equipements,
        grafana_url=GRAFANA_URL,
        username=session["username"]
    )


@app.route("/decouverte")
@login_required
def discovery():
    equipements = lister_equipements()
    alertes = get_alertes_actives()
    historique_scans = lister_historique_scans(20)
    dernier_scan = historique_scans[0][1].strftime("%d/%m/%Y %H:%M") if historique_scans and historique_scans[0][1] else None
    nb_actifs = sum(1 for eq in equipements if eq[6] == 'actif')
    nb_inactifs = sum(1 for eq in equipements if eq[6] == 'inactif')
    last_scan_ips = session.pop("last_scan_ips", None)
    last_range = session.pop("last_scan_range", None)
    if last_scan_ips:
        equipements = [eq for eq in equipements if any(ip in last_scan_ips for ip in eq[2])]
    elif last_range:
        import ipaddress
        try:
            net = ipaddress.IPv4Network(last_range, strict=False)
            equipements = [eq for eq in equipements if any(
                ipaddress.IPv4Address(ip) in net for ip in eq[2]
            )]
        except Exception:
            pass
    equipements_tries = sorted(equipements, key=lambda eq: eq[5], reverse=True) if equipements else []
    reseaux = lister_reseaux()
    return render_template(
        "decouverte.html",
        equipements=equipements_tries,
        alertes=alertes,
        historique_scans=historique_scans,
        dernier_scan=dernier_scan,
        nb_actifs=nb_actifs,
        nb_inactifs=nb_inactifs,
        total=len(equipements),
        reseaux=reseaux,
        grafana_url=GRAFANA_URL,
        username=session["username"]
    )


@app.route("/configurations/backup", methods=["POST"])
@login_required
def backup():
    debut = time.time()
    target = request.form.get("target", "").strip() or None
    ansible_hosts = ['rtr-edge-01', 'rtr-core-01', 'sw-access-srv', 'sw-access-users']
    if not target:
        # Backup tous les équipements — chaque equipement compte individuellement
        tous_eq = lister_equipements()
        statuts = {eq[0].lower(): eq[6] for eq in tous_eq}
        ansible_results = []
        for host in ansible_hosts:
            if statuts.get(host.lower()) == 'actif':
                s, m = lancer_backup(host)
                ansible_results.append(f"{host}: {'✅' if s else '❌'}")
                BACKUPS_TOTAL.labels(statut='succes' if s else 'echec', equipement=host).inc()
                increment_compteur('backups_succes' if s else 'backups_echec')
                if not s:
                    BACKUP_ECHEC_TIMESTAMP.labels(equipement=host).set(time.time())
            else:
                ansible_results.append(f"{host}: ⏭️ (inactif)")
                BACKUPS_TOTAL.labels(statut='echec', equipement=host).inc()
                BACKUP_ECHEC_TIMESTAMP.labels(equipement=host).set(time.time())
        # PCs/SRVs — actifs et inactifs, chaque equipement compte individuellement
        all_pc_srv = [eq for eq in tous_eq if eq[0].lower() not in ansible_hosts]
        nb_pc_srv_ok = 0
        nb_pc_srv_skip = 0
        for eq in all_pc_srv:
            nom_eq = eq[0]
            if eq[6] == 'actif':
                s2, m2 = lancer_backup_pc(nom_eq)
                BACKUPS_TOTAL.labels(statut='succes' if s2 else 'echec', equipement=nom_eq).inc()
                if s2:
                    nb_pc_srv_ok += 1
                else:
                    BACKUP_ECHEC_TIMESTAMP.labels(equipement=nom_eq).set(time.time())
            else:
                nb_pc_srv_skip += 1
                BACKUPS_TOTAL.labels(statut='echec', equipement=nom_eq).inc()
                BACKUP_ECHEC_TIMESTAMP.labels(equipement=nom_eq).set(time.time())
        succes = None
        ok = [r for r in ansible_results if '✅' in r]
        ko = [r for r in ansible_results if '❌' in r]
        skip_ansible = [r for r in ansible_results if '⏭️' in r]
        total_ok = len(ok) + nb_pc_srv_ok
        total_skip = len(skip_ansible) + nb_pc_srv_skip
        parts = []
        if total_ok > 0:
            parts.append(f"{total_ok} équipement(s) sauvegardés")
        if ko:
            parts.append(f"{len(ko)} échec(s): {', '.join([r.split(':')[0] for r in ko])}")
        if total_skip > 0:
            parts.append(f"{total_skip} ignoré(s) (inactifs)")
        message = " — ".join(parts) if parts else "Backup complet terminé."
    elif target.lower() not in ansible_hosts:
        # Vérifier si l'équipement est actif
        tous_eq = lister_equipements()
        statut_eq = next((eq[6] for eq in tous_eq if eq[0].lower() == target.lower()), None)
        if statut_eq != 'actif':
            succes = False
            message = f"Backup annulé — {target} est inactif."
        else:
            succes, message = lancer_backup_pc(target)
            if succes:
                message = f"Backup effectué avec succès pour {target}."
    else:
        # Vérifier si l'équipement est actif avant de lancer Ansible
        tous_eq = lister_equipements()
        statut_eq = next((eq[6] for eq in tous_eq if eq[0].lower() == target.lower()), None)
        if statut_eq != 'actif':
            succes = False
            message = f"Backup annulé — {target} est inactif."
        else:
            succes, message = lancer_backup(target)
            if succes:
                message = f"Backup effectué avec succès pour {target}."
    duree = time.time() - debut
    BACKUP_DURATION.observe(duree)
    if target:
        BACKUPS_TOTAL.labels(statut='succes' if succes else 'echec', equipement=target).inc()
        increment_compteur('backups_succes' if succes else 'backups_echec')
        if not succes:
            BACKUP_ECHEC_TIMESTAMP.labels(equipement=target).set(time.time())
    flash(message)
    next_url = request.referrer or url_for("index")
    return redirect(next_url)


@app.route("/configurations/rollback", methods=["POST"])
@login_required
def rollback():
    target_host = request.form.get("target_host")
    backup_file = request.form.get("backup_file")
    ansible_hosts = ['rtr-edge-01', 'rtr-core-01', 'sw-access-srv', 'sw-access-users']

    if not target_host:
        # Rollback complet — seulement si équipement actif en base
        tous_eq = lister_equipements()
        statuts = {eq[0].lower(): eq[6] for eq in tous_eq}
        fichiers = lister_backups()
        results = []
        skip = []
        for host in ansible_hosts:
            if statuts.get(host.lower()) == 'actif':
                host_files = [f for f in fichiers if f["equipement"].lower() == host.lower()]
                if host_files:
                    last = host_files[0]["nom_fichier"]
                    s, m = lancer_rollback(host, last)
                    ROLLBACKS_TOTAL.labels(statut='succes' if s else 'echec').inc()
                    increment_compteur('rollbacks_succes' if s else 'rollbacks_echec')
                    if not s:
                        ROLLBACK_ECHEC_TIMESTAMP.labels(equipement=host).set(time.time())
                    results.append(f"{host}: {'✅' if s else '❌'}")
                else:
                    skip.append(host)
            else:
                skip.append(f"{host} (inactif)")
                ROLLBACKS_TOTAL.labels(statut='echec').inc()
                increment_compteur('rollbacks_echec')
                ROLLBACK_ECHEC_TIMESTAMP.labels(equipement=host).set(time.time())
        # PCs/SRVs actifs — rollback JSON ; inactifs comptes en echec
        pc_srv = [eq for eq in tous_eq if eq[0].lower() not in ansible_hosts]
        nb_pc_ok = 0
        for eq in pc_srv:
            nom_eq = eq[0]
            if eq[6] == 'actif':
                s2, m2 = lancer_backup_pc(nom_eq)
                if s2:
                    nb_pc_ok += 1
            else:
                skip.append(f"{nom_eq} (inactif)")
                ROLLBACKS_TOTAL.labels(statut='echec').inc()
                increment_compteur('rollbacks_echec')
                ROLLBACK_ECHEC_TIMESTAMP.labels(equipement=nom_eq).set(time.time())

        ok = [r for r in results if '✅' in r]
        ko = [r for r in results if '❌' in r]
        total_ok = len(ok) + nb_pc_ok
        parts = []
        if total_ok > 0: parts.append(f"{total_ok} équipement(s) restaurés")
        if ko: parts.append(f"{len(ko)} échec(s): {', '.join([r.split(':')[0] for r in ko])}")
        if skip: parts.append(f"{len(skip)} ignoré(s)")
        flash(" — ".join(parts) if parts else "Rollback complet terminé.")
        return redirect(url_for("backups"))

    if not backup_file:
        flash("Paramètres manquants pour le rollback.")
        return redirect(url_for("backups"))

    # Vérifier si l'équipement est actif
    tous_eq = lister_equipements()
    statut_eq = next((eq[6] for eq in tous_eq if eq[0].lower() == target_host.lower()), None)
    if statut_eq != 'actif':
        ROLLBACKS_TOTAL.labels(statut='echec').inc()
        increment_compteur('rollbacks_echec')
        ROLLBACK_ECHEC_TIMESTAMP.labels(equipement=target_host).set(time.time())
        flash(f"Rollback annulé — {target_host} est inactif.")
        return redirect(url_for("backups"))

    succes, message = lancer_rollback(target_host, backup_file)
    ROLLBACKS_TOTAL.labels(statut='succes' if succes else 'echec').inc()
    increment_compteur('rollbacks_succes' if succes else 'rollbacks_echec')
    if not succes:
        ROLLBACK_ECHEC_TIMESTAMP.labels(equipement=target_host).set(time.time())
    flash(message)
    return redirect(url_for("backups"))




@app.route("/configurations/ssh", methods=["POST"])
@login_required
def ssh_exec():
    import paramiko, socket
    host    = request.form.get("ssh_host", "").strip()
    port    = int(request.form.get("ssh_port", 22))
    user    = request.form.get("ssh_user", "").strip()
    passwd  = request.form.get("ssh_pass", "").strip()
    cmd     = request.form.get("ssh_cmd", "").strip()
    device  = request.form.get("ssh_device", "vyos").strip()

    if not all([host, user, passwd, cmd]):
        return {"ok": False, "output": "Champs manquants."}, 400

    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(host, port=port, username=user, password=passwd, timeout=8)

        if device == "vyos":
            import re as _re
            cmd_vyos = f"/bin/vbash -i -c '{cmd}'"
            stdin, stdout, stderr = client.exec_command(cmd_vyos, timeout=15)
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")
            out = _re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", out)
            out = _re.sub(r"\x1b[=>]", "", out).replace("\r", "")
            lignes = [l for l in out.split("\n") if "vbash" not in l and "cannot set terminal" not in l]
            while lignes and not lignes[0].strip():
                lignes = lignes[1:]
            while lignes and not lignes[-1].strip():
                lignes = lignes[:-1]
            out = "\n".join(lignes)
            if not out and err:
                out = err

        else:
            # Cisco IOS / Linux : exec direct
            stdin, stdout, stderr = client.exec_command(cmd, timeout=10)
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")
            if err:
                out = out + "\n[stderr] " + err

        client.close()
        return {"ok": True, "output": out or "(aucune sortie)"}

    except socket.timeout:
        return {"ok": False, "output": f"Timeout : impossible de joindre {host}:{port}"}
    except paramiko.AuthenticationException:
        return {"ok": False, "output": "Authentification refusée."}
    except Exception as e:
        return {"ok": False, "output": f"Erreur : {str(e)}"}
@app.route("/historique")
@login_required
def backups():
    fichiers = lister_backups()
    equipements = lister_equipements()
    alertes = get_alertes_actives()
    nb_rollbacks = prom_query_simple('netops_rollbacks_total{statut="succes"}')
    nb_backups_ok = prom_query_simple('sum(netops_backups_total{statut="succes"})')
    nb_backups_ko = prom_query_simple('sum(netops_backups_total{statut="echec"})')
    dernier = fichiers[0] if fichiers else None
    total = nb_backups_ok + nb_backups_ko
    taux_succes = round((nb_backups_ok / total) * 100) if total > 0 else (100 if len(fichiers) > 0 else 0)
    return render_template("historique.html",
        fichiers=fichiers,
        equipements=equipements,
        alertes=alertes,
        nb_rollbacks=nb_rollbacks,
        taux_succes=taux_succes,
        dernier=dernier,
        username=session["username"]
    )


@app.route("/historique/download/<nom_fichier>")
@login_required
def download_backup(nom_fichier):
    return send_from_directory(BACKUPS_DIR, nom_fichier, as_attachment=True)

@app.route("/historique/supprimer/<nom_fichier>", methods=["POST"])
@login_required
def supprimer_backup(nom_fichier):
    import os
    from werkzeug.utils import secure_filename
    nom_securise = secure_filename(nom_fichier)
    chemin = os.path.join(BACKUPS_DIR, nom_securise)
    try:
        if os.path.isfile(chemin):
            os.remove(chemin)
            flash(f"Backup {nom_securise} supprimé.")
        else:
            flash(f"Fichier introuvable : {nom_securise}")
    except Exception as e:
        flash(f"Erreur suppression : {str(e)}")
    return redirect(url_for("backups"))


@app.route("/metrics")
def metrics():
    equipements = lister_equipements()
    nb_actifs = sum(1 for eq in equipements if eq[6] == 'actif')
    nb_inactifs = sum(1 for eq in equipements if eq[6] == 'inactif')
    EQUIPEMENTS_ACTIFS.set(nb_actifs)
    EQUIPEMENTS_INACTIFS.set(nb_inactifs)
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)



REPORTS_DIR = "/app/reporting/generated"


def _ensure_reports_dir():
    os.makedirs(REPORTS_DIR, exist_ok=True)


def _lister_rapports():
    _ensure_reports_dir()
    fichiers = []
    for nom in os.listdir(REPORTS_DIR):
        if nom.lower().endswith(".pdf"):
            chemin = os.path.join(REPORTS_DIR, nom)
            stat = os.stat(chemin)
            fichiers.append({
                "nom": nom,
                "taille_ko": round(stat.st_size / 1024, 1),
                "date": __import__('datetime').datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
                "mtime": stat.st_mtime,
            })
    fichiers.sort(key=lambda f: f["mtime"], reverse=True)
    return fichiers


@app.route("/rapports")
@login_required
def reports():
    alertes = get_alertes_actives()
    rapports = _lister_rapports()
    return render_template(
        "rapports.html",
        rapports=rapports,
        alertes=alertes,
        grafana_url=GRAFANA_URL,
        username=session["username"]
    )


@app.route("/rapports/generate", methods=["POST"])
@login_required
def reports_generate():
    try:
        import sys
        sys.path.insert(0, '/opt/netops-platform')
        from reporting.generate_pdf import generate_pdf
        _ensure_reports_dir()
        horodatage = __import__('datetime').datetime.now().strftime('%Y%m%d_%H%M%S')
        nom_fichier = f"rapport_netops_{horodatage}.pdf"
        chemin = os.path.join(REPORTS_DIR, nom_fichier)
        generate_pdf(chemin)
        flash(f"Rapport généré : {nom_fichier}")
    except Exception as e:
        flash(f"Erreur génération PDF : {str(e)}")
    return redirect(url_for("reports"))


@app.route("/rapports/download/<path:nom_fichier>")
@login_required
def reports_download(nom_fichier):
    from werkzeug.utils import secure_filename
    nom_securise = secure_filename(nom_fichier)
    return send_from_directory(REPORTS_DIR, nom_securise, as_attachment=True)


@app.route("/rapports/delete/<path:nom_fichier>", methods=["POST"])
@login_required
def reports_delete(nom_fichier):
    from werkzeug.utils import secure_filename
    nom_securise = secure_filename(nom_fichier)
    chemin = os.path.join(REPORTS_DIR, nom_securise)
    try:
        if os.path.exists(chemin):
            os.remove(chemin)
            flash(f"Rapport supprimé : {nom_securise}")
    except Exception as e:
        flash(f"Erreur suppression : {str(e)}")
    return redirect(url_for("reports"))


if __name__ == "__main__":
    init_compteurs_depuis_bd()
    app.run(host="0.0.0.0", port=5000, debug=False)


