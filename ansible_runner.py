import subprocess
import os
import pwd
import grp
import shutil

ANSIBLE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ansible")
BACKUPS_DIR = os.path.join(ANSIBLE_DIR, "backups")
VENV_BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "venv", "bin")
VENV_ANSIBLE_PLAYBOOK = os.path.join(VENV_BIN, "ansible-playbook")

# En local : utilise le venv. Dans Docker (pas de venv) : utilise l'exécutable système.
if os.path.isfile(VENV_ANSIBLE_PLAYBOOK):
    ANSIBLE_PLAYBOOK_BIN = VENV_ANSIBLE_PLAYBOOK
else:
    ANSIBLE_PLAYBOOK_BIN = shutil.which("ansible-playbook") or "ansible-playbook"

# Utilisateur réel à qui doivent appartenir les fichiers, même si le script tourne en root via sudo
OWNER_USER = "hakima"
OWNER_GROUP = "hakima"


def _corriger_proprietaire_backups():
    """Remet les fichiers de backups.conf au bon propriétaire après une exécution en root (sudo)."""
    try:
        uid = pwd.getpwnam(OWNER_USER).pw_uid
        gid = grp.getgrnam(OWNER_GROUP).gr_gid
    except KeyError:
        return  # utilisateur/groupe introuvable, on ignore silencieusement

    if not os.path.isdir(BACKUPS_DIR):
        return

    for nom_fichier in os.listdir(BACKUPS_DIR):
        chemin = os.path.join(BACKUPS_DIR, nom_fichier)
        try:
            os.chown(chemin, uid, gid)
        except PermissionError:
            pass


def lancer_backup(target=None):
    """Exécute le playbook de backup Ansible et retourne (succes, message)."""
    cmd = [ANSIBLE_PLAYBOOK_BIN, "playbooks/backup_configs.yml"]
    if target:
        cmd += ["--limit", target.lower()]
    try:
        resultat = subprocess.run(
            cmd,
            cwd=ANSIBLE_DIR,
            capture_output=True,
            text=True,
            timeout=240
        )
    except subprocess.TimeoutExpired:
        return False, "Le backup a dépassé le délai de 240 secondes."
    except FileNotFoundError:
        return False, f"Exécutable ansible-playbook introuvable à : {ANSIBLE_PLAYBOOK_BIN}"

    _corriger_proprietaire_backups()

    if resultat.returncode == 0:
        return True, "Backup effectué avec succès sur tous les équipements."
    else:
        sortie_complete = (resultat.stdout.strip() + "\n" + resultat.stderr.strip()).strip()
        erreur = sortie_complete[-800:]
        return False, f"Erreur lors du backup : {erreur}"



def lancer_backup_pc(target=None):
    import json, datetime, os
    from database import lister_equipements
    equipements = lister_equipements()
    if target:
        equipements = [eq for eq in equipements if eq[0].lower() == target.lower()]
    else:
        ansible_hosts = ['rtr-edge-01', 'rtr-core-01', 'sw-access-srv', 'sw-access-users']
        equipements = [eq for eq in equipements if eq[0].lower() not in ansible_hosts]
    if not os.path.isdir(BACKUPS_DIR):
        os.makedirs(BACKUPS_DIR)
    sauvegardes = []
    now = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    for eq in equipements:
        nom = eq[0]
        config = {"nom": nom, "type": eq[1], "adresses_ip": eq[2], "vlans": eq[3], "statut": eq[6], "date_backup": datetime.datetime.now().isoformat()}
        nom_fichier = f"{nom.lower().replace(' ', '-')}_{now}.conf"
        with open(os.path.join(BACKUPS_DIR, nom_fichier), 'w') as f:
            json.dump(config, f, indent=2, default=str)
        sauvegardes.append(nom)
    if sauvegardes:
        return True, f"Backup effectué pour : {', '.join(sauvegardes)}"
    return False, "Aucun équipement trouvé."

def lancer_rollback(target_host, backup_file):
    """Exécute le playbook de rollback Ansible et retourne (succes, message)."""
    try:
        resultat = subprocess.run(
            [
                ANSIBLE_PLAYBOOK_BIN, "playbooks/rollback_config.yml",
                "--extra-vars", f"target_host={target_host} backup_file={backup_file}"
            ],
            cwd=ANSIBLE_DIR,
            capture_output=True,
            text=True,
            timeout=240
        )
    except subprocess.TimeoutExpired:
        return False, "Le rollback a dépassé le délai de 240 secondes."
    except FileNotFoundError:
        return False, f"Exécutable ansible-playbook introuvable à : {ANSIBLE_PLAYBOOK_BIN}"

    if resultat.returncode == 0:
        return True, f"Rollback effectué avec succès sur {target_host} depuis {backup_file}."
    else:
        sortie_complete = (resultat.stdout.strip() + "\n" + resultat.stderr.strip()).strip()
        erreur = sortie_complete[-800:]
        return False, f"Erreur lors du rollback : {erreur}"


def lister_backups():
    """Retourne la liste des fichiers de backup, triés du plus récent au plus ancien."""
    if not os.path.isdir(BACKUPS_DIR):
        return []

    fichiers = []
    for nom_fichier in os.listdir(BACKUPS_DIR):
        chemin = os.path.join(BACKUPS_DIR, nom_fichier)
        if not os.path.isfile(chemin):
            continue

        # Format attendu : <equipement>_<AAAAMMJJ>_<HHMMSS>.conf
        nom_sans_ext = nom_fichier.rsplit(".", 1)[0]
        parties = nom_sans_ext.rsplit("_", 2)

        if len(parties) == 3:
            equipement, date_str, heure_str = parties
            horodatage_affiche = f"{date_str[6:8]}/{date_str[4:6]}/{date_str[0:4]} {heure_str[0:2]}:{heure_str[2:4]}:{heure_str[4:6]}"
        else:
            equipement = nom_sans_ext
            horodatage_affiche = "Inconnu"

        taille_ko = round(os.path.getsize(chemin) / 1024, 1)

        fichiers.append({
            "nom_fichier": nom_fichier,
            "equipement": equipement,
            "horodatage": horodatage_affiche,
            "taille_ko": taille_ko,
            "mtime": os.path.getmtime(chemin),
        })

    fichiers.sort(key=lambda f: f["mtime"], reverse=True)
    return fichiers
