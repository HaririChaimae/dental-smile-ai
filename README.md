# Dental Smile Casablanca — agent de réception

Application fonctionnelle dans `agent1` : assistant patient, disponibilités calculées depuis la base, réservation confirmée, modification/annulation après vérification d'identité et administration du cabinet. La base de connaissances fournie est conservée intégralement dans `knowledge/cabinet.md`. **Toutes les données du cabinet sont fictives.**

## Démarrer sous Windows

Prérequis : Python 3.11+, Node.js 24+ et npm. Aucune clé API, aucun service payant, aucun téléchargement de modèle nécessaire pour la démo.

Depuis la racine du projet :

```powershell
.\scripts\start.ps1
```

Ce script crée `.env`, prépare `.venv`, installe les dépendances, puis démarre les deux serveurs en arrière-plan. Si la politique PowerShell de votre organisation bloque les scripts, utilisez les commandes manuelles ci-dessous. Pour les lancements suivants avec dépendances inchangées : `./scripts/start.ps1 -SkipInstall`. Les logs sont dans `logs/` ; arrêt : `./scripts/stop.ps1`.

- Patient : http://localhost:3000
- Cabinet : http://localhost:3000/admin
- API interactive locale : http://127.0.0.1:8000/docs

| Compte démo | Identifiant | Mot de passe initial |
|---|---|---|
| Administrateur | `admin` | `DentalDemo!2026` |
| Réceptionniste | `reception` | `AccueilDemo!2026` |

Le compte réceptionniste gère les rendez-vous, coordonnées patients et demandes humaines. La configuration, le document RAG, les praticiens, les prestations et le journal sont réservés à l'administrateur. Ces identifiants sont exclusivement pour la démo locale et se changent dans `.env`.

### Démarrage manuel

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Dans un deuxième terminal :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```
## 🎥 Démonstration vidéo


https://github.com/user-attachments/assets/1c72eec2-aa3f-410e-beda-946493659326


## Parcours de démonstration

1. Ouvrir l'espace patient et choisir « Prendre rendez-vous ».
2. Choisir le soin, donner un nom fictif et un téléphone de test, indiquer s'il s'agit d'une première visite.
3. Choisir une date dans les 60 jours à venir, puis un des trois créneaux proposés. Le dimanche et les jours sans praticien compatible n'offrent pas de créneau.
4. Lire le récapitulatif, choisir ou refuser le rappel puis **confirmer explicitement**.
5. Conserver la référence `DS-…`. Le rendez-vous est stocké dans `data/dental.db`, les notifications dans une file durable. En démo elles deviennent `simulated`, aucun message n'est envoyé.
6. Ouvrir « Mes rendez-vous », saisir la référence et le même téléphone. Le code est affiché uniquement en mode démo. Après vérification, déplacer ou annuler le rendez-vous.
7. Se connecter au cabinet pour retrouver le rendez-vous, les demandes au secrétariat et la file de notifications.

Les réservations, praticiens et documents persistent après redémarrage. Les patients sont créés au fil des réservations. Aucun rendez-vous fictif prérempli ne bloque les créneaux ; les trois praticiens et 32 prestations de démonstration sont initialisés automatiquement.

## Fonctionnement de l'agent

LangGraph exécute un contrôle des urgences avant le dialogue. Les questions manquantes sont posées progressivement ; les cartes de créneaux viennent de l'agenda SQL. Le backend revalide chaque action et protège les chevauchements de durées. Le modèle ne reçoit aucun accès SQL.

Le mode gratuit utilise une recherche lexicale et des réponses documentaires extraites, avec référence à la version de la base. Le parcours de réservation et les messages de sécurité existent en français, arabe et darija ; les FAQ courantes ont des traductions de démonstration. Les autres extraits restent dans la langue du document fourni, clairement signalée. Après modification de la base, les traductions initiales sont désactivées pour éviter une information périmée. Ajouter des documents traduits et validés pour une couverture documentaire intégralement multilingue.

Les disponibilités réelles désignent celles du calendrier interne : aucune synchronisation Google/Outlook n'est préconfigurée. Ajouter les jours fériés et absences dans « Agenda → Fermetures » ; le prototype ne devine pas les dates des fêtes. Les traitements sans durée définie et les radiographies sont transférés au secrétariat. Les actes qui exigent un bilan préalable restent soumis à validation clinique ; l'agent ne décide pas de leur indication.

### ChromaDB et BGE-M3 (option)

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-rag.txt
```

Définir `RAG_MODE=bge` et redémarrer le backend. La première recherche télécharge BAAI/bge-m3, un modèle volumineux nécessitant de la mémoire et du stockage. Pour un environnement isolé, télécharger le modèle à l'avance et définir `EMBEDDING_MODEL` vers son dossier local. Le nouvel index Chroma est construit par empreinte du document dans `data/chroma/`. Les anciens index doivent être supprimés selon la politique de conservation. Le mode BGE nécessite l'image Docker adaptée installant aussi `requirements-rag.txt` ; l'image par défaut reste légère et lexicale.

### Fournisseur GPT-OSS ou autre modèle compatible

Définir dans **`.env` à la racine** `LLM_ENABLED=true`, `LLM_BASE_URL` (HTTPS, terminant généralement par `/v1`), `LLM_API_KEY` et `LLM_MODEL`. `.env.example` est uniquement un modèle de configuration et ne doit contenir aucune clé réelle. Pour OpenAI directement : `LLM_BASE_URL=https://api.openai.com/v1` et le nom exact du modèle, par exemple `LLM_MODEL=gpt-4o-mini` (sans préfixe `openai/`). Redémarrer le backend après modification.

L'activation du LLM est indépendante de `DEMO_MODE` : on peut utiliser le vrai modèle tout en gardant les notifications et les codes d'identité simulés. Le connecteur sélectionne une source parmi les passages retrouvés ; le backend restitue le texte validé. Cette stratégie limite volontairement la génération libre. Si le modèle échoue, la réponse documentaire locale reste disponible. Aucun nom, téléphone, historique de réservation ou objet patient ne lui est transmis par le workflow de réservation. Les questions comportant des identifiants sont exclues de cet appel. Les questions documentaires envoyées au fournisseur doivent rester sans renseignements personnels.

## Notifications

Confirmation, modification, annulation et rappels consentis sont écrits dans la même transaction que le rendez-vous. Le worker intégré traite les échéances toutes les 30 secondes, avec cinq tentatives et temporisation. Une modification ou annulation invalide les anciens rappels. Pour un rendez-vous pris moins de 24 heures à l'avance, aucun rappel à échéance passée n'est créé.

Hors démo, définir un endpoint `NOTIFICATION_WEBHOOK_URL` HTTPS et un secret `NOTIFICATION_WEBHOOK_TOKEN`. Contrat : requête POST JSON `{channel, to, message}`, en-têtes `Authorization: Bearer …` et `Idempotency-Key`. Le fournisseur doit renvoyer un succès HTTP après acceptation durable et dédupliquer la clé. Il adapte ensuite `sms`, `email` ou `whatsapp` à votre prestataire. Un workflow n8n peut servir d'adaptateur. Les rendez-vous patients utilisent SMS ; le canal du secrétariat est configurable avec `RECEPTION_NOTIFICATION_CHANNEL` et `RECEPTION_NOTIFICATION_TO`. Sans fournisseur, les envois externes échouent explicitement ; aucune réussite n'est inventée.

## Docker / PostgreSQL

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

Le frontend est exposé uniquement sur `127.0.0.1:3000`. PostgreSQL et FastAPI restent sur le réseau interne Compose. Le frontend relaie les API vers `backend:8000`. Les volumes gardent les données. `docker compose down` arrête les services sans effacer les volumes. Ne pas ajouter `-v` si vous souhaitez conserver les rendez-vous.

Au premier démarrage, le schéma initial SQLAlchemy est créé. `backend/migrations/001_postgres.sql` installe la contrainte d'exclusion des chevauchements. `python -m backend.app.manage migrate` permet de préparer explicitement le schéma. Pour les évolutions futures du schéma, prévoir des migrations versionnées supplémentaires et une sauvegarde avant application ; `create_all` ne transforme pas des colonnes déjà existantes.

## Vérification

Depuis la racine :

```powershell
python -m unittest discover -s backend/tests -v
cd frontend
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
```

Les tests utilisent une base SQLite temporaire indépendante. Ils couvrent le cycle de réservation, le chevauchement des durées, la simultanéité, les dates fermées/hors horizon, les rôles, les codes à usage unique, la confidentialité, les langues, les urgences, l'absence de réponse documentaire, les injections et les pannes du fournisseur IA. Le mode BGE et les fournisseurs externes nécessitent leurs propres tests après configuration. L'environnement de réalisation ne disposait pas d'un moteur Docker actif ; les validations PostgreSQL/Docker doivent être exécutées sur un hôte équipé.

## Sauvegarde et restauration

Générer une clé avec `python -m backend.app.manage key`, puis la mettre dans `BACKUP_KEY` dans `.env`. La conserver aussi séparément des sauvegardes, hors du dépôt. Ensuite :

```powershell
python -m backend.app.manage backup --file backups/dental-backup.enc
# Arrêter les serveurs avant une restauration ; cette commande remplace la base configurée.
python -m backend.app.manage restore --file backups/dental-backup.enc --confirm-overwrite
```

SQLite utilise sa fonction de sauvegarde cohérente. PostgreSQL nécessite `pg_dump` et `pg_restore` installés sur l'hôte. Les sauvegardes sont chiffrées par Fernet et authentifiées. Tester périodiquement la restauration sur une base isolée. Le document validé et les réglages sont inclus dans la sauvegarde SQL ; les index Chroma sont reconstruisibles.

## Avant utilisation avec de vrais patients

Suivre [le guide d'exploitation](docs/exploitation.md), prévoir HTTPS, des secrets propres, un fournisseur de codes réellement opérationnel, la validation du cabinet des traductions et politiques médicales, une politique de conservation et la validation des mesures nécessaires à la loi marocaine 09-08. Ce prototype n'est pas une certification de conformité ni un service médical.

Voir [l'architecture](docs/architecture.md) pour les composants, le modèle et les workflows.

Résultats et limites des vérifications : [rapport de validation](docs/validation.md).
