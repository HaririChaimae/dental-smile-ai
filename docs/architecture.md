# Architecture Dental Smile

Application locale dans agent1. Les informations et les personnes de la base fournie sont fictives.

## Composants

Next.js/TypeScript fournit le chat patient et le tableau de bord. Les requêtes `/api/*` sont relayées vers FastAPI, sans exposer de secret au navigateur. FastAPI valide chaque action, contrôle les rôles et effectue les transactions SQLAlchemy. SQLite sert au démarrage local ; Docker Compose utilise PostgreSQL. LangGraph orchestre détection des urgences, dialogue et recherche documentaire. Le mode démo est déterministe ; le fournisseur OpenAI-compatible est optionnel et limité à la reformulation de documents, sans droit de mutation SQL.

## Données

- Dentist : nom, domaines, jours de travail.
- Service : libellé, tarif indicatif, durée, praticiens compatibles.
- Appointment : référence aléatoire, patient, téléphone, service, praticien, début/fin UTC, statut, consentement aux rappels, propriétaire de session.
- Session : jeton haché, rôle, expiration, état du dialogue et rendez-vous vérifiés.
- Verification : référence et session, code haché, expiration et tentatives.
- Knowledge : document validé et version. Le Markdown fourni est la source initiale.
- Notification : boîte d'envoi transactionnelle, état, tentatives et date.
- Handoff : demande de rappel liée à la session.
- Audit : action, acteur et identifiant de ressource ; aucun contenu de conversation ni téléphone.
- Closure : indisponibilité d'un praticien ou du cabinet.

## Réservation

Motif → nom → téléphone → nouveau patient → date → jusqu'à trois créneaux calculés → choix → récapitulatif → confirmation explicite → transaction → notification. Les créneaux respectent Africa/Casablanca, les jours du praticien, les pauses, les fermetures, la durée et la limite de 60 jours. Une réservation concurrente est revalidée dans la transaction : verrou de ligne par praticien sous PostgreSQL, `BEGIN IMMEDIATE` sous SQLite. Une contrainte d'exclusion PostgreSQL protège aussi les écritures hors application.

## Sécurité

Sessions opaques HttpOnly et SameSite strict, expiration, contrôle d'origine et limitation de débit persistée en base. Identité vérifiée par code à usage unique avant lecture/modification/annulation d'une réservation existante. En démo uniquement, le code est affiché pour tester. Hors démo, seul le canal de notification reçoit le code. L'admin et le réceptionniste ont des permissions distinctes. Les prompts ne peuvent pas appeler les opérations SQL.

## Arborescence

`backend/app/` API, modèles, sécurité, agenda, outils, agent, RAG, notifications ; `backend/tests/` tests d'intégration ; `backend/migrations/` protection PostgreSQL ; `frontend/app/` interface ; `knowledge/` document initial ; `scripts/` démarrage et sauvegarde ; `docs/` exploitation.
