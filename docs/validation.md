# Validation du prototype — 9 décembre 2026

## Backend

`python -m unittest discover -s backend/tests -v` : **29 tests réussis**. Réservation, confirmation explicite, chevauchements de durée, requêtes concurrentes, droits patient/personnel, OTP à usage unique, absence d'exposition du code hors démo, modification, annulation, calendrier fermé, horizon, paramètres horaires, coordonnées patients, transfert humain, versions documentaires, réponses inconnues, langues, urgences, panne IA, notifications simulées et sauvegarde/restauration chiffrée. Trois tests supplémentaires couvrent le modèle configuré, son utilisation en mode démo et son interrupteur de désactivation.

Le test de sauvegarde vérifie aussi le refus d'une clé incorrecte. La suite refuse d'initialiser ses fixtures si la base n'est pas dans son dossier temporaire dédié. Une comparaison SHA-256 avant/après exécution a confirmé que la base locale n'était pas modifiée. Les données fictives créées pendant le contrôle initial ont été retirées.

## Frontend

`npm test` : **2 tests réussis** pour conserver la date et l'heure locale transmises par l'agenda, indépendamment des règles de fuseau du navigateur. `npm run build` : compilation de production et TypeScript réussis, pages `/` et `/admin` produites.

## Interface et HTTP

HTTP 200 sur `/`, `/admin` et `/api/clinic` via le proxy Next.js. Contrôle visuel du chat et du tableau de bord dans le navigateur. Parcours guidé jusqu'aux propositions de créneaux, authentification administrateur, calendrier mensuel, affichage corrigé à 09h00, puis déconnexion du compte de test. Le parcours complet de création/modification/annulation est couvert par les tests API.

## Configuration et limites de vérification

Syntaxe des scripts PowerShell et `docker compose config --quiet` validées. Moteur Docker arrêté sur la machine : images, PostgreSQL, contrainte d'exclusion et sauvegarde PostgreSQL non exécutés ici. Recherche BGE-M3/Chroma, fournisseur GPT-OSS et adaptateurs SMS/email/WhatsApp non exercés sans leur configuration. Aucun SMS, email ou WhatsApp externe n'a été envoyé. Le responsive et le mode sombre sont implémentés ; le contrôle visuel effectué était sur ordinateur.

Connexion OpenAI existante corrigée : clé déplacée de `.env.example` vers `.env` ignoré par Git, endpoint officiel `/v1`, modèle `gpt-4o-mini` sans préfixe de fournisseur, activation indépendante des notifications démo via `LLM_ENABLED`. Un appel réel, contenant uniquement une question sur les horaires fictifs et une source publique du prototype, a renvoyé HTTP 200 et sélectionné le passage attendu. La clé exposée lors de l'inspection doit être remplacée par l'utilisateur.

Les serveurs utilisés pour la vérification ont été arrêtés. Démarrer le projet avec `./scripts/start.ps1` selon le README.
