# Cloud-Native NetOps Platform

### Network Automation · Cloud · DevSecOps · GitOps

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Ansible](https://img.shields.io/badge/Ansible-EE0000?style=for-the-badge&logo=ansible&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?style=for-the-badge&logo=terraform&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?style=for-the-badge&logo=grafana&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)
![ArgoCD](https://img.shields.io/badge/ArgoCD-EF7B4D?style=for-the-badge&logo=argo&logoColor=white)

## Présentation du projet

Conception et réalisation d'une plateforme Cloud-Native NetOps
pour l'automatisation, la gestion et la supervision des infrastructures réseau.

Ce projet a été réalisé dans le cadre d'un Projet de Fin d'Année (PFA)
à l'ENSA Marrakech, durant un stage de deux mois chez OCP Group,
site Gantour, de juillet à août 2026, puis enrichi après le stage.

| Information | Description |
|---|---|
| Auteur | Hakima BATRAH |
| Établissement | ENSA Marrakech |
| Filière | Réseaux, Systèmes et Services Programmables |
| Entreprise d'accueil | OCP Group — Site Gantour |
| Encadrant professionnel | M. Zakaria JABLI |
| Domaine | Cloud Computing, DevOps et NetOps |

Le projet repose sur un environnement réseau simulé avec GNS3.
Il ne constitue pas une application officielle d'OCP et ne contient
pas de données du réseau de production.

## Objectifs

- Centraliser la gestion des équipements réseau.
- Automatiser la découverte des équipements.
- Automatiser la sauvegarde et la restauration des configurations.
- Superviser la disponibilité et les performances des équipements.
- Centraliser les alertes et les incidents.
- Automatiser la génération des rapports.
- Industrialiser le déploiement avec les pratiques DevSecOps et GitOps.

## Architecture globale

```mermaid
flowchart TD
    U[Administrateur réseau] --> F[Application Flask]

    subgraph LAB["Infrastructure réseau — GNS3"]
        R[Routeurs VyOS]
        S[Switches Cisco]
        P[Postes VPCS]
        L[Serveurs Linux]
    end

    F --> D[Découverte Nmap / SNMP]
    F --> A[Ansible / SSH]
    F --> DB[(PostgreSQL)]

    D --> LAB
    A --> LAB

    LAB --> E[SNMP / Blackbox / Node Exporters]
    E --> PR[Prometheus]
    F --> PR
    PR --> G[Grafana]
    PR --> AM[Alertmanager]
    AM --> F

    F --> PDF[Rapports PDF]
    CR[CronJob Kubernetes] --> PDF
    PDF --> MAIL[Notifications email]

    subgraph CICD["DevSecOps et GitOps"]
        GH[GitHub] --> CI[GitHub Actions]
        CI --> CK[Checkov]
        CK --> DO[Docker Build]
        DO --> TR[Trivy]
        TR --> REG[GHCR]
        GH --> AR[ArgoCD]
        AR --> K3[K3s]
        REG --> K3
    end

    TF[Terraform] --> K3
    K3 --> F
```

## Stack technologique

| Couche | Technologies |
|---|---|
| Simulation réseau | GNS3, VyOS, Cisco EtherSwitch, VPCS |
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Base de données | PostgreSQL |
| Découverte réseau | Nmap, SNMP |
| Automatisation | Ansible, SSH, Paramiko |
| Conteneurisation | Docker |
| Orchestration | Kubernetes, K3s |
| Infrastructure as Code | Terraform |
| Monitoring | Prometheus, Grafana |
| Alerting | Alertmanager |
| Exporters | SNMP, Blackbox, Node Exporter |
| CI/CD | GitHub Actions |
| DevSecOps | Checkov, Trivy, Gitleaks |
| Container Registry | GitHub Container Registry |
| GitOps | ArgoCD |
| Reporting | ReportLab, SMTP, Kubernetes CronJob |

## Fonctionnalités principales

| Module | Description |
|---|---|
| Authentification | Accès à l'interface d'administration |
| Tableau de bord | Indicateurs de disponibilité, alertes et sauvegardes |
| Topologie réseau | Visualisation des équipements et des connexions |
| Découverte réseau | Scan IP et identification des équipements |
| Console SSH | Administration distante des équipements |
| Gestion des configurations | Sauvegarde et restauration avec Ansible |
| Historique | Consultation et téléchargement des sauvegardes |
| Supervision | Collecte et visualisation des métriques |
| Alertes | Centralisation des incidents remontés par Alertmanager |
| Reporting | Génération et export de rapports PDF |

## Aperçu de la plateforme

### 1. Infrastructure réseau simulée — GNS3

![Topologie GNS3](docs/screenshots/gns3-topology.png)

### 2. Tableau de bord NetOps

![Tableau de bord](docs/screenshots/dashboard.png)

### 3. Visualisation de la topologie réseau

![Topologie réseau](docs/screenshots/network-topology.png)

### 4. Découverte automatique des équipements

![Découverte réseau](docs/screenshots/network-discovery.png)

### 5. Sauvegarde et restauration des configurations

![Sauvegardes Ansible](docs/screenshots/ansible-backup.png)

### 6. Supervision des serveurs Linux — Grafana

![Grafana serveurs](docs/screenshots/grafana-servers.png)

### 7. Supervision des équipements réseau — Grafana

![Grafana réseau](docs/screenshots/grafana-network.png)

### 8. Pipeline CI/CD et DevSecOps — GitHub Actions

![Pipeline DevSecOps](docs/screenshots/devsecops.png)

### 9. Déploiement GitOps — ArgoCD

![ArgoCD](docs/screenshots/argocd.png)

Ces captures proviennent de l'environnement original de validation du projet.

## Automatisation réseau

L'automatisation repose sur des playbooks Ansible permettant
la sauvegarde et la restauration des configurations des équipements
VyOS et Cisco.

Les identifiants sont gérés avec Ansible Vault dans l'environnement
opérationnel. Un modèle sans identifiants réels est fourni dans
la version portfolio.

## Infrastructure Cloud-Native

- Conteneurisation de l'application Flask avec Docker.
- Orchestration et gestion des déploiements avec K3s.
- Automatisation du déploiement initial avec Terraform.
- Gestion des services et des tâches planifiées avec Kubernetes.
- Stockage des paramètres sensibles avec Kubernetes Secrets.

## Observabilité et supervision

Prometheus collecte les métriques de l'application et des équipements
réseau à travers différents exporters.

Grafana permet de visualiser les indicateurs de disponibilité,
les performances des serveurs et le trafic réseau.

Alertmanager centralise les alertes et prend en charge
les notifications par email.

L'application expose également un endpoint `/metrics`.

## Pipeline DevSecOps

```mermaid
flowchart LR
    A[Git Push] --> B[GitHub Actions]
    B --> C[Checkov]
    C --> D[Docker Build]
    D --> E[Trivy]
    E --> F[GHCR]
```

Le pipeline de l'environnement original comprend :

1. Analyse de sécurité des fichiers Terraform et Dockerfile avec Checkov.
2. Analyse informative des manifests Kubernetes.
3. Construction de l'image Docker.
4. Analyse des vulnérabilités et des secrets avec Trivy.
5. Publication de l'image dans GitHub Container Registry.

Le pipeline original a été exécuté avec succès.
Les résultats Checkov Kubernetes comportent des recommandations
non bloquantes documentées comme limites du projet.

Dans ce dépôt portfolio, le pipeline est fourni sous forme
de modèle dans `.github/workflows/devsecops.yml.example`.

## Déploiement GitOps

```mermaid
flowchart LR
    A[Modification des manifests] --> B[GitHub]
    B --> C[ArgoCD]
    C --> D[Cluster K3s]
    D --> E[Application NetOps]
```

ArgoCD assure la synchronisation des manifests Kubernetes
depuis le dépôt Git de l'environnement opérationnel.

La synchronisation automatique et l'option selfHeal sont configurées.
L'application originale a été vérifiée avec les états Healthy et Synced.

## Sécurité

- Variables d'environnement pour les secrets applicatifs.
- Ansible Vault pour les identifiants réseau.
- Kubernetes Secrets pour les mots de passe applicatifs, SMTP et Grafana.
- Authentification de l'interface web.
- Analyse statique avec Checkov.
- Analyse des images Docker avec Trivy.
- Analyse des secrets avec Gitleaks.
- Exclusion des fichiers sensibles du versionnement.

La version publique a été créée sans l'ancien historique Git,
sans le coffre Ansible opérationnel et sans les sauvegardes réseau.
Le scan Gitleaks initial n'a détecté aucune fuite.

## Structure du dépôt

```text
cloud-native-netops/
├── .github/workflows/       # Modèle du pipeline DevSecOps
├── ansible/                 # Inventaire et playbooks
├── deploy/                  # Manifests Kubernetes
├── monitoring/              # Supervision et alerting
├── reporting/               # Génération des rapports PDF
├── static/                  # Ressources graphiques et CSS
├── templates/               # Interfaces web
├── terraform/               # Infrastructure as Code
├── app.py                   # Application Flask
├── ansible_runner.py        # Exécution Ansible
├── config.py                # Configuration
├── database.py              # Accès PostgreSQL
├── discovery.py             # Découverte réseau
├── Dockerfile               # Construction de l'image
├── requirements.txt         # Dépendances Python
├── .env.example             # Modèle de configuration
└── README.md
```

## Installation et configuration

### Prérequis

- Python 3 et PostgreSQL.
- Nmap et Ansible.
- Docker, K3s et Terraform pour le déploiement.
- GNS3 pour reproduire le laboratoire réseau.

### Préparation locale

```bash
git clone https://github.com/hakima617/cloud-native-netops.git
cd cloud-native-netops

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
```

Avant de lancer l'application :

- Configurer PostgreSQL et les variables d'environnement.
- Adapter les adresses IP et les plages réseau du laboratoire.
- Créer le coffre Ansible à partir de vault.example.yml.
- Configurer les identifiants et les paramètres SMTP.

### Préparation du déploiement Kubernetes

- Adapter les chemins locaux /opt/netops-platform.
- Configurer les références des images Docker et GHCR.
- Créer les Kubernetes Secrets nécessaires.
- Adapter les URL de supervision.
- Configurer le pipeline GitHub Actions si nécessaire.

Terraform et les manifests Kubernetes sont fournis comme références
de l'architecture originale.

Cette version portfolio nécessite une configuration adaptée
et son déploiement indépendant n'a pas encore été validé.

## Limites et perspectives

- Amélioration de la portabilité des configurations.
- Remplacement progressif des volumes hostPath.
- Renforcement des contextes de sécurité Kubernetes.
- Utilisation de namespaces dédiés.
- Gestion plus avancée des secrets.
- Réduction des vulnérabilités résiduelles des images.
- Extension vers des infrastructures cloud publiques.

## Auteur

**Hakima BATRAH**

Élève ingénieure à l'ENSA Marrakech  
Réseaux, Systèmes et Services Programmables  
Cloud Computing | DevOps | Network Automation

[GitHub](https://github.com/hakima617) |
[LinkedIn](https://www.linkedin.com/in/ACoAAFQkLJYBwFKjKZ04hznQ-DfSxZFuaWnvnMo/)

---

Projet académique — ENSA Marrakech — 2026
