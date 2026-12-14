import psycopg2
from werkzeug.security import check_password_hash
from config import DB_CONFIG


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def inserer_ou_maj_equipement(equipement):
    conn = get_connection()
    cur = conn.cursor()

    query = """
        INSERT INTO equipements
            (adresse_ip, adresse_mac, nom_equipement, constructeur,
             type_equipement, systeme_exploitation, vlan, statut, derniere_decouverte)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (adresse_ip)
        DO UPDATE SET
            adresse_mac = EXCLUDED.adresse_mac,
            nom_equipement = EXCLUDED.nom_equipement,
            constructeur = EXCLUDED.constructeur,
            type_equipement = EXCLUDED.type_equipement,
            systeme_exploitation = EXCLUDED.systeme_exploitation,
            vlan = EXCLUDED.vlan,
            statut = EXCLUDED.statut,
            derniere_decouverte = CURRENT_TIMESTAMP;
    """

    cur.execute(query, (
        equipement.get("adresse_ip"),
        equipement.get("adresse_mac"),
        equipement.get("nom_equipement"),
        equipement.get("constructeur"),
        equipement.get("type_equipement"),
        equipement.get("systeme_exploitation"),
        equipement.get("vlan"),
        equipement.get("statut", "actif"),
    ))

    conn.commit()
    cur.close()
    conn.close()


def marquer_inactifs(ips_detectees):
    """Marque comme 'inactif' tous les équipements en base absents du dernier scan."""
    conn = get_connection()
    cur = conn.cursor()

    if ips_detectees:
        placeholders = ",".join(["%s"] * len(ips_detectees))
        query = f"""
            UPDATE equipements
            SET statut = 'inactif'
            WHERE adresse_ip NOT IN ({placeholders})
              AND statut != 'inactif';
        """
        cur.execute(query, tuple(ips_detectees))
    else:
        cur.execute("UPDATE equipements SET statut = 'inactif' WHERE statut != 'inactif';")

    conn.commit()
    cur.close()
    conn.close()


def lister_equipements():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            nom_equipement,
            type_equipement,
            array_agg(adresse_ip ORDER BY adresse_ip) as ips,
            array_agg(vlan ORDER BY adresse_ip) as vlans,
            array_agg(statut ORDER BY adresse_ip) as statuts,
            MAX(derniere_decouverte) as derniere_decouverte,
            CASE WHEN bool_or(statut = 'actif') THEN 'actif' ELSE 'inactif' END as statut_global
        FROM equipements
        GROUP BY nom_equipement, type_equipement
        ORDER BY nom_equipement;
    """)
    resultats = cur.fetchall()
    cur.close()
    conn.close()
    return resultats


def enregistrer_scan(nb_equipements_trouves, nb_actifs, nb_inactifs):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO scans_history (nb_equipements_trouves, nb_actifs, nb_inactifs)
        VALUES (%s, %s, %s);
    """, (nb_equipements_trouves, nb_actifs, nb_inactifs))
    conn.commit()
    cur.close()
    conn.close()


def lister_historique_scans(limite=20):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, date_scan, nb_equipements_trouves, nb_actifs, nb_inactifs
        FROM scans_history
        ORDER BY date_scan DESC
        LIMIT %s;
    """, (limite,))
    resultats = cur.fetchall()
    cur.close()
    conn.close()
    return resultats


def verifier_utilisateur(username, password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT password_hash FROM users WHERE username = %s;", (username,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    if result and check_password_hash(result[0], password):
        return True
    return False


def lister_reseaux():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, nom_vlan, plage_cidr, date_ajout FROM reseaux_scan ORDER BY id;")
    resultats = cur.fetchall()
    cur.close()
    conn.close()
    return resultats

def ajouter_reseau(nom_vlan, plage_cidr):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO reseaux_scan (nom_vlan, plage_cidr) VALUES (%s, %s);", (nom_vlan, plage_cidr))
    conn.commit()
    cur.close()
    conn.close()

def supprimer_reseau(reseau_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM reseaux_scan WHERE id = %s;", (reseau_id,))
    conn.commit()
    cur.close()
    conn.close()


def get_compteur(nom):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT valeur FROM compteurs_prometheus WHERE nom = %s", (nom,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return float(result[0]) if result else 0.0

def increment_compteur(nom, valeur=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO compteurs_prometheus (nom, valeur, updated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (nom) DO UPDATE
        SET valeur = compteurs_prometheus.valeur + %s, updated_at = NOW()
    """, (nom, valeur, valeur))
    conn.commit()
    cur.close()
    conn.close()

def get_tous_compteurs():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT nom, valeur FROM compteurs_prometheus")
    result = {row[0]: float(row[1]) for row in cur.fetchall()}
    cur.close()
    conn.close()
    return result
