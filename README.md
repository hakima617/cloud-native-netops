# Plateforme Cloud-Native NetOps — OCP Group, site Gantour

![DevSecOps](https://github.com/hakima617/netops-platform/actions/workflows/devsecops.yml/badge.svg)

Projet de fin d'année (PFA, 8 semaines) — ENSA Marrakech, filière RSSP, 4ème année.
Entreprise d'accueil : OCP Group, site Gantour. Encadrant : M. JABLI Zakaria.

## Objectif

Conception et déploiement d'une plateforme Cloud-Native NetOps pour l'automatisation,
l'observabilité et la gestion des infrastructures réseau : découverte des équipements,
sauvegarde et restauration des configurations, supervision et alertes, rapports.

## Architecture

| Couche | Technologies |
|---|---|
| Réseau simulé | GNS3 (VyOS, Cisco EtherSwitch, VPCS, conteneurs Docker) |
| Découverte | Python (nmap + SNMP asynchrone) → PostgreSQL |
| Application web | Flask (authentification, tableau de bord, scan, sauvegarde/restauration, console SSH) |
| Automatisation réseau | Ansible (sauvegarde et rollback des configurations VyOS et Cisco) |
| Conteneurisation et orchestration | Docker, K3s (Kubernetes léger) |
| Infrastructure as Code | Terraform |
| Observabilité | Prometheus, Grafana, SNMP Exporter, Blackbox Exporter, Alertmanager |
| Rapports | Génération PDF (ReportLab) et envoi par email, CronJob Kubernetes |

## Fonctionnalités

| Page | Rôle |
|---|---|
| Tableau de bord | Vue d'ensemble : équipements, disponibilité, alertes actives, sauvegardes |
| Topologie réseau | Carte du réseau découvert |
| Découverte (scan IP) | Scan des plages réseau, gestion des réseaux à scanner |
| Gestion des configurations | Sauvegarde, restauration et console SSH sur les équipements |
| Historique et sauvegardes | Consultation, téléchargement et suppression des sauvegardes |
| Alertes et incidents | Alertes remontées par Alertmanager |
| Rapports et exports | Génération, téléchargement et suppression de rapports PDF |

L'application expose aussi `/metrics`, consommé par Prometheus.

## Sécurité

- Secrets applicatifs (clé Flask, mot de passe de la base) fournis par variables d'environnement
  (`.env`, non versionné ; modèle dans `.env.example`).
- Identifiants réseau (VyOS, Cisco) chiffrés avec **Ansible Vault** (la clé du coffre n'est pas versionnée).
- Mot de passe SMTP et secrets applicatifs injectés dans K3s via **Kubernetes Secrets**.
- Routes protégées par authentification, à l'exception du point de collecte `/metrics`.

## Structure du dépôt

```
.
├── app.py                  # Application Flask (routes)
├── config.py, database.py  # Configuration et accès PostgreSQL
├── discovery.py            # Découverte réseau (nmap, SNMP)
├── ansible_runner.py       # Exécution des playbooks Ansible
├── templates/, static/     # Interface web
├── ansible/                # Playbooks, inventaire, coffre chiffré
├── monitoring/manifests/   # Prometheus, Grafana, Alertmanager, exporters, CronJob
├── reporting/              # Génération et envoi des rapports
├── terraform/              # Déploiement sur K3s
├── Dockerfile
└── deploy/k3s-deployment.yaml
```

## Démarrage rapide (développement local)

Prérequis : Python 3, nmap et une base PostgreSQL accessible.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis renseigner les valeurs
python app.py
```

## Déploiement sur K3s

```bash
cd terraform
terraform init
terraform apply
```

Terraform exporte l'image `netops-flask:v1`, l'importe dans K3s, applique
`deploy/k3s-deployment.yaml` puis redémarre le déploiement. Les composants de supervision se
déploient avec `kubectl apply -f monitoring/manifests/<fichier>.yaml`.

## Chaîne DevSecOps et GitOps

Pipeline GitHub Actions (`.github/workflows/devsecops.yml`), exécuté à chaque push :
Checkov (Terraform, Dockerfile, manifests Kubernetes), build de l'image, Trivy
(blocage sur CRITICAL et HIGH corrigeables), publication sur `ghcr.io`.
Déploiement GitOps : ArgoCD synchronise `deploy/` depuis GitHub (synchronisation
automatique avec `selfHeal`). **Un changement de déploiement passe par un push Git**,
pas par `terraform apply`.

Secrets créés dans le cluster (hors dépôt) : `netops-app-secrets`, `netops-smtp-secret`,
`netops-vault-secret` (clé Ansible Vault), `ghcr-pull` (lecture de l'image),
`repo-netops` (clé de déploiement en lecture seule, namespace `argocd`).

Limites documentées : 74 HIGH Debian sans correctif amont, `hostPath` pour
templates/static/reporting/backups, conteneur exécuté en root (nmap), namespace `default`,
secrets injectés en variables d'environnement.

## Avancement

Réalisé : réseau simulé, découverte, interface Flask, Ansible, Docker/K3s/Terraform,
supervision et alerting, rapports PDF quotidiens, sécurisation des secrets,
pipeline DevSecOps, publication GHCR, GitOps avec ArgoCD.
À venir : rapport de stage final.

## Contexte académique

Ce projet a été réalisé dans le cadre d'un PFA à l'ENSA Marrakech,
durant un stage chez OCP Group.

La plateforme repose sur une infrastructure réseau simulée avec GNS3.
Elle ne constitue pas une application officielle d'OCP et ne contient
pas de données du réseau de production.

## Version portfolio

Cette version ne contient ni identifiants réels, ni sauvegardes réseau,
ni historique Git de développement.

Avant le déploiement :
- Configurer les variables du fichier .env.
- Créer et chiffrer le coffre Ansible à partir de vault.example.yml.
- Créer les Kubernetes Secrets, notamment grafana-admin-secret.
- Adapter les chemins /opt/netops-platform.
- Configurer les adresses SMTP et les destinataires.
- Adapter les références aux images GHCR et les URL de supervision.
- Configurer le pipeline fourni dans devsecops.yml.example.

Le pipeline est fourni comme exemple et reste désactivé dans cette version.
