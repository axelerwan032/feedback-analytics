# Feedback Analytics

Les entreprises reçoivent des milliers de retours clients par semaine et personne ne les lit.
Cette application les analyse automatiquement (sentiment, thème, urgence, résumé) et les expose
dans un tableau de bord : volume, évolution du sentiment, thèmes qui fâchent, verbatim cliquable.

Tout tourne sur votre machine, avec **votre propre clé d'API**. Aucun compte à créer, aucun
service à installer, aucune donnée envoyée ailleurs que chez le fournisseur que vous choisissez.

![Vue d'ensemble](docs/screenshot-overview.png)

`46 tests` · `20 endpoints` · `40 thèmes métier + other` · `2 processus` · `1 fichier SQLite` · `5 dépendances`

---

## Ce que ça fait

- **Ingestion** : `POST /v1/feedback`, lot de 500 maximum, import CSV (virgule ou point-virgule),
  dédoublonnage par source et identifiant externe.
- **Analyse** : sentiment sur `[-1, +1]` avec confiance, thème parmi 40, urgence, résumé d'une
  phrase, langue. Chaque analyse est versionnée, une ré-analyse n'écrase pas la précédente.
- **Tableau de bord** : quatre écrans. Vue d'ensemble (volume, sentiment, satisfaction, top
  thèmes), thèmes, explorateur avec recherche sans accents, réglages.
- **Votre clé, votre modèle** : Gemini, tout service compatible OpenAI (Groq, Mistral, OpenRouter,
  DeepSeek, vLLM, Azure), ou Ollama en local. Les clés sont chiffrées avant écriture.
- **Sans clé** : l'application fonctionne, en heuristique locale (lexique et mots-clés). Aucune
  requête réseau n'est faite dans ce mode.
- **Deux thèmes** : clair et sombre, choisis depuis la barre latérale et mémorisés d'une session
  à l'autre. Les deux polices (Space Grotesk, Inter) sont embarquées : aucun CDN, donc aucun
  appel réseau au chargement.

![Explorateur](docs/screenshot-explorer.png)

Le même écran, en thème sombre :

![Explorateur en thème sombre](docs/screenshot-dark.png)

## Démarrage

Prérequis : Windows, Python 3.12, Node 20 ou plus. Sur ce poste : Python 3.12.10, Node 24.22.1.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
#   collez la valeur obtenue dans MASTER_ENCRYPTION_KEY, et changez SECRET_KEY

.\.venv\Scripts\python.exe -m scripts.seed --n 400
```

Puis, dans deux terminaux :

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
.\.venv\Scripts\python.exe -m worker.run
```

L'interface est servie par l'API sur <http://localhost:8000>, la documentation sur `/docs`.
Si l'interface n'apparaît pas, c'est que le front n'est pas construit :

```powershell
cd web; npm install; npm run build; cd ..
```

Le worker est un processus à part : sans lui, les retours s'accumulent en file et le rail de
l'interface affiche « worker à l'arrêt ». C'est le comportement voulu, rien n'est perdu.

## Ajouter une clé

Dans l'interface, écran **Réglages**, ou en ligne de commande :

```bash
curl -X POST http://localhost:8000/v1/providers \
  -H "X-API-Key: dev-key" -H "Content-Type: application/json" \
  -d '{"kind":"gemini","label":"Gemini","model":"gemini-2.0-flash","api_key":"VOTRE_CLE"}'
```

`POST /v1/providers/{id}/test` envoie un retour d'exemple et enregistre le verdict
(`valid`, `invalid` ou `quota_exceeded`). Le worker relit la base à chaque cycle : la clé prend
effet sans redémarrage.

## Comment ça marche

```
CSV / API
   │
   ▼
FastAPI (uvicorn :8000) ──▶ SQLite en WAL ──▶ worker (python -m worker.run)
   │                          file = colonne          │
   │                          feedback.status          │
   └── tableau de bord ◀── analyses, thèmes ◀─────────┘
                                                       │
                                                       ▼
                                        votre fournisseur LLM (clé chiffrée)
```

Deux étages d'analyse, un seul point de décision :

1. **Heuristique locale** : lexique avec gestion de la négation, mots-clés de la taxonomie.
   Zéro appel réseau, zéro coût. C'est le mode par défaut tant qu'aucune clé n'est configurée.
2. **Fournisseur de l'utilisateur** : le texte est pseudonymisé (email, téléphone, IBAN), puis
   envoyé avec la liste fermée des 40 thèmes. La réponse doit être un JSON conforme au schéma ;
   une tentative de réparation est faite, ensuite on retombe sur l'heuristique et le motif d'échec
   est écrit en base.

Une panne de fournisseur ne bloque jamais la file : le retour est analysé, l'échec est tracé
(`fallback_reason`), et le tableau de bord compte ces replis séparément.

## Endpoints

20 routes sous `/v1`, documentées sur `/openapi.json`.

| Méthode | Route | Rôle |
|---|---|---|
| `POST` | `/v1/feedback` | Créer un retour (`X-API-Key`) |
| `POST` | `/v1/feedback/batch` | Créer 1 à 500 retours |
| `GET` | `/v1/feedback` | Lister, rechercher, filtrer |
| `GET` | `/v1/feedback/{id}` | Détail et historique des analyses |
| `POST` | `/v1/feedback/{id}/reanalyze` | Remettre en file |
| `POST` | `/v1/import/csv` | Importer un CSV |
| `GET` | `/v1/export/feedback.csv` | Exporter (mêmes filtres que la liste) |
| `GET` | `/v1/analytics/overview` | Indicateurs et qualité du routage |
| `GET` | `/v1/analytics/timeseries` | Série temporelle |
| `GET` | `/v1/topics` | Taxonomie avec volumes |
| `PATCH` | `/v1/topics/{key}` | Renommer un thème |
| `GET` `POST` `DELETE` | `/v1/providers…` | Ajouter, tester, activer, révoquer une clé |
| `POST` `GET` | `/v1/auth/login` `/me` | Session d'administration |
| `GET` | `/v1/health` | API, file, worker, catalogue |

## Tests

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

46 tests, dont ceux qui portent vraiment quelque chose :

- un envoi répété ne crée pas de doublon, mais deux textes identiques venus de deux clients
  distincts restent deux lignes ;
- une ré-analyse ajoute une version et déplace le marqueur de version courante, sans écraser ;
- le job d'un worker tué en plein travail repasse en file au redémarrage (zéro perte) ;
- aucune donnée personnelle n'atteint le fournisseur, vérifié avec un fournisseur espion ;
- JSON cassé réparé en deux appels, `429` repris puis succès, clé jamais renvoyée en clair ;
- une ligne CSV invalide est rejetée avec son numéro de ligne, les autres passent.

Le front se vérifie sans navigateur : `cd web; npx tsc --noEmit`.

## Choix techniques

| Sujet | Décision | Pourquoi |
|---|---|---|
| Base | SQLite en WAL, 6 tables | un fichier, aucune installation, suffisant pour des dizaines de milliers de retours |
| File de jobs | colonne `status` + reprise au démarrage | pas de Redis, pas de broker, perte nulle au redémarrage |
| Historique | `run_no` + `is_current` | comparer deux analyses sans écraser la première |
| Clés | Fernet, masque seul exposé | un secret en base doit être illisible sans la clé maître |
| Fournisseurs | un contrat, une méthode réseau par adaptateur | ajouter Groq ou Mistral coûte un fichier et une ligne |
| Front | Vite + React 19 + Tailwind, servi par FastAPI | un seul port en démonstration, pas de CORS |

## Limites assumées

- **Lectures non authentifiées** sur `localhost`. L'écriture et la gestion des clés exigent une
  clé API. Un vrai compte utilisateur serait la suite logique.
- **Mono-utilisateur**, sans multi-tenant ni rôles.
- **Aucun déploiement** : c'est une démonstration locale, pas un service.
- **Pas de réentraînement** : l'analyse vient du fournisseur ou de l'heuristique, aucun modèle
  n'est entraîné ici.
- L'heuristique est un lexique : elle rate le sarcasme et les tournures indirectes. C'est
  précisément ce que la clé d'API corrige.

## Ce qui n'existe pas encore

GIF de démonstration, connecteurs natifs (Zendesk, Trustpilot), alertes, analyse par aspect,
multi-utilisateur. Le détail est au cahier des charges, section « hors périmètre ».

## Provenance

Le projet part de trois prototypes écrits en parallèle, audités ligne à ligne (notes 8/10, 6/10,
4/10). Cette application en garde la mécanique de file, l'idempotence et les adaptateurs de
fournisseurs, et rejette ce qui ne tenait pas : stockage JSON réécrit en entier, analyse
synchrone dans la requête HTTP, interface en un fichier monolithique. Le document de référence
reste [`CAHIER_DES_CHARGES.md`](CAHIER_DES_CHARGES.md), avec les corrections `CF-01` à `CF-11`
qu'il liste.
