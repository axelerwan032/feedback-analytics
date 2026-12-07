# Cahier des charges — Feedback Analytics

**Plateforme d'analyse des retours clients par NLP et Machine Learning**

| | |
|---|---|
| **Nom de code** | `feedback-analytics` |
| **Type** | Projet personnel (portfolio / démonstration de compétences) |
| **Version du document** | **2.0** |
| **Statut** | Architecture finale arbitrée, validée pour réalisation |
| **Année** | 2026 |
| **Périmètre d'exécution** | Poste local (Windows 11), aucun déploiement |
| **Mode LLM** | **Local-first** (Ollama + encodeur maison) · **BYOK** en option |
| **Matériel cible** | i7-14650HX · 16 Go DDR5 · **RTX 5060 8 Go (Blackwell, sm_120)** |

### Historique des révisions

| Version | Nature | Contenu |
|---|---|---|
| 0.1 | Brouillon | Cadrage initial, périmètre fonctionnel |
| 0.2 | Révision | Choix SQLite + file sans service externe (abandon Docker/Postgres/Redis) |
| 0.3 | Révision | Adoption du mode BYOK pour le LLM, abstraction multi-provider |
| 1.0 | Référence | Document complet : exigences, architecture, données, API, évaluation, planning |
| **2.0** | **Refonte après audit** | Fusion des 3 MVP prototypés (§5), architecture finale à **3 étages** (§6), cible GPU/Blackwell (§11), stratégie ML et distillation (§15), corrections obligatoires `CF-01`→`CF-11`, exigences et planning révisés |

> **Ce qui change entre 1.0 et 2.0, en une phrase :** le projet passe de *« plateforme qui appelle un LLM via une clé utilisateur »* à *« plateforme qui **entraîne son propre modèle**, l'utilise par défaut, et n'appelle un LLM que lorsque le modèle local hésite »* — le BYOK devenant une option de comparaison et de qualité premium.

---

## Table des matières

1. [Contexte et objectif](#1-contexte-et-objectif)
2. [Glossaire](#2-glossaire)
3. [Périmètre](#3-périmètre)
4. [Acteurs et cas d'usage](#4-acteurs-et-cas-dusage)
5. [Bilan des trois versions minimales et décision de fusion](#5-bilan-des-trois-versions-minimales-et-décision-de-fusion)
6. [Architecture finale](#6-architecture-finale)
7. [Exigences fonctionnelles](#7-exigences-fonctionnelles)
8. [Exigences non fonctionnelles](#8-exigences-non-fonctionnelles)
9. [Architecture technique détaillée](#9-architecture-technique-détaillée)
10. [Stack technique](#10-stack-technique)
11. [Socle matériel et environnement cible](#11-socle-matériel-et-environnement-cible)
12. [Modèle de données](#12-modèle-de-données)
13. [Contrat d'API](#13-contrat-dapi)
14. [Pipeline d'analyse et routage](#14-pipeline-danalyse-et-routage)
15. [Stratégie ML : données, distillation, entraînement, évaluation](#15-stratégie-ml--données-distillation-entraînement-évaluation)
16. [Conception du mode BYOK](#16-conception-du-mode-byok)
17. [Interface utilisateur](#17-interface-utilisateur)
18. [Sécurité, données personnelles et conformité](#18-sécurité-données-personnelles-et-conformité)
19. [Tests et évaluation](#19-tests-et-évaluation)
20. [Observabilité et exploitation locale](#20-observabilité-et-exploitation-locale)
21. [Planning et jalons](#21-planning-et-jalons)
22. [Risques et mesures de maîtrise](#22-risques-et-mesures-de-maîtrise)
23. [Livrables et critères de recette](#23-livrables-et-critères-de-recette)
24. [Hors périmètre et évolutions](#24-hors-périmètre-et-évolutions)
25. [Annexes](#25-annexes)

---

## 1. Contexte et objectif

### 1.1 Contexte

Les entreprises reçoivent des milliers de retours clients par semaine (enquêtes, avis, tickets, app stores, emails). L'exploitation manuelle est impossible : personne ne lit 5 000 commentaires pour savoir *« pourquoi nos clients sont mécontents ce mois-ci »*.

**Feedback Analytics** ingère ces retours via une API, les analyse automatiquement (sentiment, thème, urgence, résumé) et expose le résultat dans un tableau de bord : volumétrie, évolution du sentiment, thèmes récurrents, commentaires sources cliquables.

### 1.2 Objectif du projet

Projet **personnel destiné à un portfolio**. Il ne vise pas un usage commercial mais la démonstration de compétences sur quatre axes :

| Axe | Ce que le projet doit prouver |
|---|---|
| **Ingénierie backend** | API versionnée, traitement asynchrone, file persistante, migrations, idempotence, gestion d'erreurs, tests |
| **NLP / ML appliqué** | Embeddings, classification, clustering non supervisé, **entraînement d'un modèle**, distillation, reranking |
| **Architecture de coût** | Routage à 3 étages : modèle local → LLM local → LLM distant optionnel ; **0 € d'inférence par défaut** |
| **Rigueur d'évaluation** | Trois jeux de données séparés, métriques mesurées, comparaison de 6 configurations, suivi des coûts |

### 1.3 Objectifs mesurables

| Réf. | Objectif | Indicateur |
|---|---|---|
| **O-1** | Démarrer et voir des résultats sans compétence technique | `setup` → `seed` → dashboard peuplé en < 5 min |
| **O-2** | Sentiment fiable | F1 macro ≥ 0,80 sur le jeu de test humain |
| **O-3** | Couverture thématique utile | ≥ 85 % des retours rattachés à un thème ≠ `other` |
| **O-4** | Coût d'exploitation nul pour l'auteur | **0 €** : tout tourne en local, hors ligne |
| **O-5** | Modèle maison compétitif | F1 local ≥ F1 d'un LLM cloud de référence, à coût nul |
| **O-6** | Fonctionnement hors ligne | Aucun appel réseau nécessaire en mode `local` |
| **O-7** | Reproductibilité | Installation sans Docker, sans compte cloud, sans carte bancaire |

### 1.4 Contraintes

| Réf. | Contrainte | Origine |
|---|---|---|
| **C-1** | Pas de Docker | poste |
| **C-2** | Pas de PostgreSQL ni Redis installés | poste |
| **C-3** | Aucun déploiement, exécution locale uniquement | utilisateur |
| **C-4** | Aucun coût récurrent | utilisateur |
| **C-5** | LLM distant **optionnel**, clé fournie par l'utilisateur (BYOK) | utilisateur |
| **C-6** | Windows 11, PowerShell, Python système 3.15 | environnement |
| **C-7** | GPU RTX 5060 8 Go (Blackwell, **sm_120**) — exige CUDA 12.8+ | matériel |

---

## 2. Glossaire

| Terme | Définition |
|---|---|
| **Retour (feedback)** | Unité de contenu client analysée : commentaire libre, avis, réponse d'enquête |
| **Sentiment** | Polarité : `positive`, `negative`, `neutral`, `mixed`, avec un score dans `[-1, +1]` |
| **Thème (topic)** | Catégorie métier stable décrivant le sujet d'un retour (ex. `livraison.delais`) |
| **Taxonomie** | Ensemble structuré et versionné des thèmes (`docs/taxonomy.yml`) |
| **Centroïde** | Vecteur moyen des retours d'un thème, base de l'assignation par similarité |
| **Encodeur** | Petit modèle Transformer (MiniLM/XLM-R) produisant un embedding et/ou une classification |
| **Reranker** | Cross-encoder qui réordonne les thèmes candidats en lisant (texte, thème) ensemble |
| **Distillation** | Utilisation d'un LLM comme « professeur » pour produire des labels servant à entraîner un petit modèle |
| **Escalade** | Décision de déléguer une prédiction à l'étage supérieur (local → LLM local → LLM distant) |
| **Golden set** | Jeu de retours annotés manuellement, servant de référence et de test verrouillé |
| **Artefact** | Fichier de modèle entraîné + métriques + versions de librairies, versionné et activable |
| **BYOK** | *Bring Your Own Key* : l'utilisateur fournit sa propre clé de fournisseur LLM distant |
| **Idempotence** | Propriété garantissant qu'un envoi répété ne crée pas de doublon |
| **Prompt version** | Identifiant de version du prompt + schéma de sortie, tracé sur chaque analyse |

---

## 3. Périmètre

### 3.1 Dans le périmètre (MVP final)

1. **API d'ingestion** : envoi unitaire et par lot, authentifiée par clé API, idempotente, avec import/export CSV.
2. **Pipeline asynchrone** : pseudonymisation, langue, embedding, sentiment, thème, résumé, urgence.
3. **Modèle local maison** : encodeur fine-tuné pour le sentiment + prototypes de thèmes + reranker.
4. **Routage à 3 étages** : local par défaut, escalade LLM local (Ollama), escalade LLM distant (BYOK) optionnelle.
5. **Chaîne ML complète** : distillation, entraînement, artefacts versionnés, évaluation comparative.
6. **Taxonomie de 40 thèmes** livrée par défaut, éditable, avec découverte de thèmes émergents par clustering.
7. **Interface** : 5 écrans (Vue d'ensemble, Thèmes, Explorateur, Modèles, Réglages).
8. **Qualité logicielle** : tests, lint, typage, CI, décisions d'architecture documentées.

### 3.2 Hors périmètre (explicite)

| Élément exclu | Justification |
|---|---|
| Multi-tenant, RLS, isolation par client | Projet mono-utilisateur local |
| SSO / OAuth / MFA | Un compte local suffit ; le sujet n'est pas la sécurité d'accès |
| Facturation, abonnements, quotas commerciaux | Hors objectif portfolio |
| Connecteurs natifs (Zendesk, Trustpilot, App Store…) | L'import CSV couvre le besoin de démonstration |
| Webhooks sortants, alertes temps réel, emails | Non nécessaire au parcours de démonstration |
| Déploiement (cloud, Kubernetes, Terraform, release CI/CD) | Contrainte C-3 |
| Docker / conteneurisation | Contrainte C-1 (réintégrable plus tard) |
| Entraînement d'un LLM ou QLoRA sur un 7–8B | 8 Go de VRAM, gains marginaux vs. encodeur, coût d'ingénierie disproportionné |
| Fine-tuning d'un modèle de résumé | Les résumés restent au LLM |
| Multi-langue au-delà de FR/EN | Modèles multilingues conservés, mais évaluation sur FR uniquement |
| Application mobile, API publique d'analytique | Hors objectif |

---

## 4. Acteurs et cas d'usage

### 4.1 Acteurs

| Acteur | Description | Droits |
|---|---|---|
| **Analyste** | Consulte les analyses, filtre, renomme les thèmes, entraîne des modèles | Lecture, édition taxonomie, entraînement |
| **Intégrateur** | Envoie les retours via l'API ou un CSV | Écriture de retours |
| **Système** | Worker d'analyse, planificateur, routeur | Traitement interne |
| **Ollama (local)** | Fournisseur LLM local, sans clé | Inférence |
| **Fournisseur distant** | Service externe appelé avec la clé BYOK, **optionnel** | Inférence |

### 4.2 Cas d'usage principaux

| Réf. | Cas d'usage | Acteur | Résultat attendu |
|---|---|---|---|
| **UC-01** | Envoyer un retour via l'API | Intégrateur | `202` + identifiant, analyse déclenchée |
| **UC-02** | Envoyer un lot de retours | Intégrateur | `202` + décompte acceptés/rejetés |
| **UC-03** | Importer un fichier CSV | Analyste | Retours créés, rapport d'import |
| **UC-04** | Consulter la vue d'ensemble | Analyste | Volume, sentiment, top thèmes, taux d'escalade |
| **UC-05** | Explorer les retours d'un thème | Analyste | Liste filtrable + exemples représentatifs |
| **UC-06** | Rechercher dans les retours | Analyste | Résultats classés par pertinence |
| **UC-07** | Renommer / fusionner un thème | Analyste | Taxonomie à jour, analyses reclassées |
| **UC-08** | Distiller des labels via le LLM local | Analyste | 5 000 labels candidats, vérifiables |
| **UC-09** | Entraîner le modèle de sentiment | Analyste | Artefact versionné + métriques + comparaison |
| **UC-10** | Activer / revenir à un artefact | Analyste | Routage utilisant la version choisie |
| **UC-11** | Comparer 6 configurations | Analyste | `docs/eval_report.md` régénéré |
| **UC-12** | Configurer une clé LLM distante (BYOK) | Analyste | Clé chiffrée, testée, utilisée en escalade |

---

## 5. Bilan des trois versions minimales et décision de fusion

Trois prototypes ont été produits en parallèle. Audit réalisé sur le code, les tests, l'interface et la documentation. Cette section fixe **ce qu'on garde, ce qu'on jette et pourquoi**.

### 5.1 Synthèse comparative

| Critère | **A** — `mvp (1)` | **B** — `minimal` | **C** — `mvp` |
|---|---|---|---|
| Stack | FastAPI + worker séparé + SQLite | Express + React 19 + JSON | FastAPI + JS vanilla + SQLite |
| Volume | 43 fichiers | 23 fichiers | 15 fichiers (+ 7 `.pyc` commités) |
| Structure | `api/ worker/ ml/ tests/ docs/` | `src/server` + `src/components` | tout dans `app/main.py` |
| Tests | **16 tests pertinents** | 0 | 1 |
| Traitement asynchrone | ✅ worker + reprises | ❌ synchrone | ❌ `BackgroundTasks` |
| Persistance | SQLite WAL + transactions | fichier JSON réécrit en entier | SQLite |
| BYOK | interface + `Fake` seulement | ✅ **Gemini + OpenAI-compatible** | ❌ |
| Interface | 1 fichier HTML/JS (13 Ko) | ✅ **React 19 + Tailwind, 4 vues** | HTML minimal |
| Honnêteté du README | ✅ tableau des écarts | ⚠️ annonces inexactes | ✅ limites assumées |
| **Note d'audit** | **8/10** | 6/10 | 4/10 |

### 5.2 Ce que chaque version apporte réellement

**A — la rigueur d'ingénierie.** Vraie sémantique de file (`claim_next()` en `BEGIN IMMEDIATE`, `recover_stuck()` au démarrage, `attempts`, `MAX_ATTEMPTS`, `last_error`), idempotence, limites de lot, format d'erreur unifié, import/export CSV. Et surtout **des tests qui testent ce qui compte** : perte de job quand le worker meurt, cycle `retry → failed → reanalyze`, et **`test_pii_never_reaches_provider`** qui place un *spy* en guise de provider et vérifie qu'aucune adresse email n'arrive au LLM. Le sentiment gère la négation par clauses sans traverser la ponctuation ni « mais » : la meilleure implémentation des trois, et remplaçable sans changer de signature.

**B — le produit.** Interface React complète (squelettes de chargement, états vides soignés, 4 vues, icônes), clés masquées, **et le seul BYOK réellement implémenté** : appels Gemini et OpenAI-compatible, `response_format: json_object`, taxonomie énumérée dans le prompt, repli silencieux sur l'heuristique locale. Directement récupérable.

**C — la lucidité documentaire.** Le README est le plus honnête des trois. Mais tout est dans `app/main.py`, la file n'est pas persistante, l'analyseur découpe les mots **sans normaliser les accents** (donc `"retard,"` ne matche pas `"retard"`), et des `.pyc` sont dans l'archive. Rien de technique à récupérer.

### 5.3 Table de provenance — architecture finale

| Module final | Origine | Décision et justification |
|---|---|---|
| `api/routers/feedback.py` — ingestion, batch, erreurs, CSV | **A** | Complet et testé ; on corrige la déduplication (`CF-01`) |
| `api/db.py` — connexion, transactions, WAL | **A → migré** | La logique de `tx()` et le mode WAL sont conservés ; on passe à **SQLAlchemy 2 + Alembic** (§10.1) car le schéma passe de 6 à 12 tables et évoluera |
| `worker/pipeline.py` — claim/reprise/retenues | **A** | Cœur du système, on ne touche à rien d'autre qu'à l'appel du prédicteur |
| `worker/sentiment.py` — lexique + négation | **A → dégradé** | Conservé comme **`HeuristicFallback`** : mode sans modèle (CI, démo hors ligne, tests déterministes). Devient l'étage ⓪ derrière le nouveau prédicteur |
| `worker/textutil.py` — normalisation accents | **A** | Corrige le défaut de C |
| `worker/pii.py` — regex email/IBAN/téléphone | **A** | Conservé tel quel (Presidio plus tard) |
| `worker/topics.py` — assignation | **A → enrichi** | Ajout des **centroïdes** et du **reranker** (§15) |
| `worker/llm/base.py` — `LLMProvider` | **A** | Étendu : `complete_json()` avec schéma, `Usage`, `supports_json_schema` |
| `worker/llm/fake.py` | **A** | Conservé, indispensable en CI |
| `worker/llm/gemini.py` | **B** | Adaptateur porté de TypeScript vers Python |
| `worker/llm/openai_compat.py` | **B** | Idem — couvre Groq, Mistral, OpenRouter, vLLM, Azure, DeepSeek |
| `worker/llm/ollama.py` | **nouveau** | Étages ② du routage, rendu possible par la RTX 5060 (§11) |
| `worker/predictor.py` + `worker/router.py` | **nouveau** | Cœur de l'architecture 2.0 (§14) |
| `web/` — interface | **B**, portée en Vite + React | Les composants B sont conservés, le Next.js de la v1.0 est **abandonné** (`ADR-11`). Aucun code de A/C conservé côté UI |
| `web/index.html` de A | **rejeté** | 13 Ko monolithiques, inmaintenable au-delà de 4 écrans |
| `feedback-store.json` de B | **rejeté** | Réécriture intégrale non atomique = corruption au premier arrêt brutal (`CF-08`) |
| `zipService.ts` de B | **rejeté** | Artefact de générateur, sans rapport avec le produit |
| `app/main.py` de C | **rejeté** | Monolithique, file non persistante |
| `tests/` | **A**, étendus | + tests des adaptateurs (respx), du routeur, des artefacts |
| `ml/seed.py` | **A** | Étendu : taxonomie 40 thèmes, 5 000 retours |
| `docs/taxonomy.yml` | **A** | Passé de 11 à 40 thèmes |
| `tasks.ps1` | **A** | Étendu : `gpucheck`, `distill`, `train`, `eval`, `bench` |
| `README.md` | **style de A** | Tableau des écarts + chiffres mesurés |
| `ml/distill.py`, `train_*.py`, `fit_prototypes.py`, `evaluate.py` | **nouveau** | Chaîne ML absente des trois prototypes |

### 5.4 Corrections obligatoires (issues de l'audit)

| Réf. | Défaut | Source | Correctif | Priorité |
|---|---|---|---|---|
| **CF-01** | Déduplication sur `(content_hash, source, external_id)` : deux clients distincts écrivant « Merci ! » sont fusionnés silencieusement | A | `dedup_key` calculé en application : `source\|external_id` si `external_id` fourni, sinon `source\|content_hash\|jour` ; plus `Idempotency-Key` | **P0** |
| **CF-02** | `analysis` unique par `feedback_id` : une ré-analyse **écrase** l'historique, impossible de comparer deux versions de modèle | A | Clé composite `(feedback_id, model_version, prompt_version)` + index unique partiel `is_current` | **P0** |
| **CF-03** | Aucun timeout ni reprise sur les appels fournisseur | B | `httpx` avec `timeout=30` + `tenacity` (2 reprises, backoff exponentiel) | **P0** |
| **CF-04** | Sortie JSON non validée, `JSON.parse` en aveugle | B | Schéma Pydantic + validation + une tentative de réparation, puis escalade | **P0** |
| **CF-05** | Aucune normalisation des accents dans l'analyseur | C | `textutil.normalize()` de A | P1 |
| **CF-06** | `__pycache__/*.pyc` versionnés | C | `.gitignore` + `git rm --cached` | P1 |
| **CF-07** | Interface en un seul fichier HTML de 13 Ko | A | Remplacée par le front React (B) | P1 |
| **CF-08** | Store JSON réécrit intégralement, non atomique | B | SQLite (déjà retenu) | **P0** |
| **CF-09** | `package.json` générique, `"start": "node server.ts"` cassé, README incohérent avec `bun.lock` | B | `package.json` propre, scripts vérifiés, README aligné | P1 |
| **CF-10** | Analyse synchrone dans la requête HTTP | B | Worker (déjà retenu) | — |
| **CF-11** | Aucune des trois versions n'a de golden set ni de script d'évaluation | A+B+C | §15 : trois jeux de données, harnais d'éval, 6 configurations | **P0** |

---

## 6. Architecture finale

### 6.1 Le principe : trois étages, un seul point de décision

```
                          ┌───────────────────────────────┐
  POST /v1/feedback ─────▶│  File persistante (SQLite)    │
                          └───────────────┬───────────────┘
                                          ▼
                          ┌───────────────────────────────┐
                          │  Worker : pipeline + routeur  │
                          └───────────────┬───────────────┘
                                          ▼
   ┌──────────────────────────────────────────────────────────────────┐
   │ ⓪ Heuristique (repli)   lexique + négation + note         ~1 ms │
   │     usage : mode sans modèle, CI, tests déterministes            │
   ├──────────────────────────────────────────────────────────────────┤
   │ ① Encodeur maison       sentiment + confiance      p95 ~45 ms    │
   │     + centroïdes        thème + marge                            │
   │     + reranker          réordonne les 5 candidats  p95 ~65 ms    │
   │     coût : 0 € · déterministe · hors ligne                       │
   ├──────────────────────────────────────────────────────────────────┤
   │ ② LLM local (Ollama)    résumé, arbitrage, urgence   ~1,5 s      │
   │     coût : 0 € · hors ligne · pas de quota                       │
   ├──────────────────────────────────────────────────────────────────┤
   │ ③ LLM distant (BYOK)    qualité premium, comparaison  ~1,8 s     │
   │     coût : clé utilisateur · OPTIONNEL · jamais requis           │
   └──────────────────────────────────────────────────────────────────┘
```

**La règle** : on répond à l'étage le plus bas qui atteint le seuil de confiance. Chaque escalade est **tracée** (`predicted_by`, `escalated_reason`, `confidence`) et **alimente le réentraînement** (boucle d'apprentissage actif).

### 6.2 Vue logique complète

```
┌──────────────────────────────────────────────────────────────────┐
│ Navigateur — React 19 + Vite + Tailwind 4 (5 écrans)             │
└───────────────────────────┬──────────────────────────────────────┘
                            │ HTTP/JSON
┌───────────────────────────▼──────────────────────────────────────┐
│ API — FastAPI (Uvicorn :8000)                                    │
│  routers : feedback · topics · analytics · providers · models ·   │
│            training · system                                      │
│  auth : X-API-Key (ingestion) · cookie signé (interface)          │
└───────┬──────────────────────────────────────────────┬───────────┘
        │ émission de tâche                            │ lecture/écriture
┌───────▼──────────────┐                      ┌────────▼─────────────┐
│ File persistante     │                      │ SQLite (WAL)         │
│ (statut + reprise,   │                      │  data/app.db         │
│  sans service)       │                      │  FTS5 · embeddings   │
└───────┬──────────────┘                      └────────▲─────────────┘
        │ consommation                                │
┌───────▼─────────────────────────────────────────────┴────────────┐
│ Worker (processus dédié)                                         │
│  pipeline : langue → PII → embedding → routage 3 étages          │
│  tâches planifiées : clustering des `other`, agrégats            │
│  entraînement : distillation, fine-tune, artefacts               │
└───────┬──────────────────────────────────────────────────────────┘
        │
        ├──▶ Artefacts locaux (models/{run_id}/model.onnx)   GPU
        ├──▶ Ollama (localhost:11434) — Qwen3 8B / Llama 3.1 8B
        └──▶ Fournisseur distant (BYOK) — HTTPS, optionnel
```

### 6.3 Décisions d'architecture (ADR)

| Réf. | Décision | Alternative écartée | Motif |
|---|---|---|---|
| **ADR-01** | Monolithe modulaire (`api/ worker/ ml/ web/`) | Microservices | Surengénierie pour un projet solo |
| **ADR-02** | SQLite en mode WAL | PostgreSQL + pgvector | Contrainte C-2 ; suffisant jusqu'à ~500 k retours ; portabilité §12.6 |
| **ADR-03** | Recherche vectorielle en mémoire (numpy) | pgvector, sqlite-vec | 50 k × 1 024 dims = 200 Mo, < 10 ms ; interface `VectorStore` remplaçable |
| **ADR-04** | File = colonne de statut + reprise au démarrage | Redis + Celery/ARQ, Huey | Contrainte C-2 ; **déjà implémenté et testé dans A** ; zéro dépendance |
| **ADR-05** | **Local-first** : encodeur maison par défaut | LLM distant par défaut | Coût 0, latence, déterminisme, hors ligne (§11) |
| **ADR-06** | **Ollama comme étage ②** dans la config cible | Free tier cloud comme étage ② | Pas de quota, pas de condition d'utilisation, pas de réseau |
| **ADR-07** | BYOK en étage ③, optionnel | BYOK comme seul mode | C-4 + argument souveraineté pour un usage entreprise |
| **ADR-08** | Sentiment par encodeur fine-tuné | Sentiment par LLM | Déterministe, mesurable, gratuit, reproductible en CI |
| **ADR-09** | LLM restreint à choisir parmi des candidats | LLM classant parmi 40 thèmes | Coût et fiabilité : liste fermée, moins d'hallucinations |
| **ADR-10** | Sorties LLM contraintes par JSON Schema | Texte libre parsé | Validation Pydantic, `CF-04` |
| **ADR-11** | **Frontend Vite + React** (au lieu de Next.js 15) | Next.js App Router | Le dashboard est un SPA local derrière FastAPI : pas de SEO, pas de SSR, un seul build servi en statique. Le code de B est réutilisable tel quel → gain de 3–4 jours |
| **ADR-12** | `torch` CUDA 12.8+ (sm_120) + export ONNX | Wheels cu121/cu124 | Blackwell n'a pas de kernels dans les anciennes builds (§11.1) |
| **ADR-13** | Distillation par LLM **local** | Distillation via API distante | Supprime le problème de conditions d'utilisation et le coût |
| **ADR-14** | Python 3.12 dans un venv `uv` | Python 3.15 système | Wheels `torch` indisponibles sur 3.15 |
| **ADR-15** | Pas d'exécution de code arbitraire | Notebook / `eval()` | Sécurité, surface infinie |

---

## 7. Exigences fonctionnelles

> **P0** = indispensable · **P1** = attendu · **P2** = bonus. Chaque exigence a des critères d'acceptation vérifiables.

### 7.1 Ingestion

**EF-01 — Envoi unitaire** *(P0)* — `POST /v1/feedback` → `202`. *Acceptation* : avec clé valide et `content` non vide, réponse `{id, status:"queued", deduplicated:false}` ; ligne créée en `status='queued'`.

**EF-02 — Envoi par lot** *(P0)* — `POST /v1/feedback/batch`, 1 à 500 items. *Acceptation* : 500 → `202 {accepted, rejected}` ; 501 → `422` explicite.

**EF-03 — Idempotence** *(P0)* — Un envoi répété (`Idempotency-Key` identique, ou `external_id` + source identiques) ne crée pas de doublon. *Acceptation* : second appel retourne l'`id` existant avec `deduplicated:true`.

**EF-04 — Pas de fusion abusive** *(P0, `CF-01`)* — Deux retours de contenus identiques mais de sources ou d'`external_id` différents créent **deux** lignes. *Acceptation* : deux `POST` avec le même texte et des `external_id` distincts → 2 identifiants.

**EF-05 — Traçabilité de la source** *(P1)* — Source (`api`, `csv`, `synthetic`, nom libre), `external_id`, note 1–5, métadonnées JSON.

**EF-06 — Validation stricte** *(P0)* — `content` vide ou > 5 000 caractères → `422` avec `field` et `reason`.

### 7.2 Traitement

**EF-07 — Analyse asynchrone** *(P0)* — L'ingestion ne bloque jamais. *Acceptation* : worker arrêté, l'API répond `202` ; au redémarrage, le retour est analysé (0 perte).

**EF-08 — Détection de langue** *(P1)* — `fr`/`en`/`other` stockée ; confiance faible signalée.

**EF-09 — Pseudonymisation avant tout transfert** *(P0)* — Emails, téléphones, IBAN, NIR remplacés par des jetons **avant** tout appel à un fournisseur (local ou distant). *Acceptation* : test avec provider-espion, aucun `@` dans le payload reçu.

**EF-10 — Sentiment** *(P0)* — Label + score `[-1, 1]` + confiance, avec la source de prédiction.

**EF-11 — Assignation de thème** *(P0)* — Thème de la taxonomie ou `other`, avec confiance et marge entre les deux meilleurs candidats.

**EF-12 — Résumé** *(P1)* — Une phrase ≤ 200 caractères (étage ② ou ③).

**EF-13 — Urgence** *(P2)* — `low|medium|high`, dérivé localement ou par LLM.

**EF-14 — Reprise sur erreur** *(P0)* — 2 reprises avec backoff, puis `failed` avec cause. *Acceptation* : 3 tentatives puis `failed`, réanalysable manuellement.

**EF-15 — Versionnement des analyses** *(P0, `CF-02`)* — Chaque analyse porte `prompt_version`, `model_version`, `predicted_by`. Une ré-analyse **ajoute** une version et déplace le marqueur `is_current`. *Acceptation* : deux ré-analyses → 3 lignes en base, 1 seule `is_current=1` ; l'historique reste consultable.

**EF-16 — Traçabilité de l'escalade** *(P1)* — `predicted_by ∈ {heuristic, local, local_rerank, llm_ollama, llm_byok}` et `escalated_reason ∈ {low_confidence, low_margin, provider_error, manual}`.

### 7.3 Taxonomie et thèmes

**EF-17 — Taxonomie par défaut** *(P0)* — `docs/taxonomy.yml` : **40 thèmes** (clé, libellé, description, famille), amorçage idempotent.

**EF-18 — Édition** *(P1)* — Renommer, modifier une description ; répercussion partout.

**EF-19 — Fusion** *(P1)* — Fusionner deux thèmes réassigne les retours et archive l'absorbé (`status='merged'`, `merged_into`).

**EF-20 — Thèmes émergents** *(P1)* — Tâche de clustering (HDBSCAN sur embeddings) sur les `other` ; libellé proposé par LLM pour chaque cluster ≥ 5 retours. *Acceptation* : propositions listées avec taille, exemples et libellé ; **rien n'est créé sans validation**.

**EF-21 — Prototypes de thèmes** *(P0)* — Recalcul des centroïdes à partir des labels ; activable/désactivable comme artefact.

### 7.4 Modèles entraînés

**EF-22 — Distillation** *(P1)* — `POST /v1/training/distill` génère des labels candidats via le LLM **local**, en tâche de fond. *Acceptation* : 5 000 labels produits, marqués `origin='llm_local'`, `verified=0` ; reprise possible après interruption.

**EF-23 — Entraînement du sentiment** *(P1)* — `POST /v1/training/sentiment` → artefact versionné (`models/{run_id}/model.onnx`) + `metrics.json` + carte de modèle.

**EF-24 — Entraînement du reranker** *(P2)* — Cross-encoder sur paires (texte, description de thème) ; améliore la précision top-1 des thèmes.

**EF-25 — Gestion des artefacts** *(P1)* — Lister, comparer, activer, archiver. Un seul artefact actif par type. *Acceptation* : activer un artefact change immédiatement le comportement du worker, sans redémarrage.

**EF-26 — Rejouabilité d'un artefact** *(P1)* — `training_runs` stocke données utilisées (hash), hyperparamètres, versions de librairies, seed. *Acceptation* : rejouer produit des métriques identiques à 1e-6.

**EF-27 — Repli sans artefact** *(P0)* — Sans modèle entraîné, le système fonctionne avec l'heuristique et/ou le LLM. *Acceptation* : sur un dépôt vierge, `seed` puis dashboard fonctionnels sans aucun entraînement.

### 7.5 Routage et escalade

**EF-28 — Routage à seuils** *(P0)* — Confiance ≥ `τ_sent` **et** marge ≥ `τ_margin` → réponse locale ; sinon escalade.

**EF-29 — Chaîne d'escalade configurable** *(P1)* — `local → ollama → byok` ; chaque étage sauté si indisponible, avec motif tracé.

**EF-30 — Mode hors ligne strict** *(P0)* — Un réglage interdit tout appel distant. *Acceptation* : mode actif + clé BYOK configurée → **aucune** requête sortante (vérifié par test réseau).

**EF-31 — Calibration des seuils** *(P2)* — Les seuils sont calibrés sur le jeu de validation et stockés en base, pas codés en dur.

### 7.6 Fournisseurs LLM (BYOK + local)

**EF-32 — Gestion des fournisseurs** *(P1)* — Ajouter, tester, définir par défaut, révoquer (fournisseur, `base_url`, modèle, clé).

**EF-33 — Chiffrement des clés** *(P0)* — Fernet (clé maître en variable d'environnement) ; jamais renvoyée en clair, jamais journalisée. *Acceptation* : `GET /v1/providers` ne contient qu'un masque ; les logs de test ne contiennent pas la clé.

**EF-34 — Test de validité** *(P1)* — `POST /v1/providers/{id}/test` → `valid | invalid | quota_exceeded`.

**EF-35 — Détection d'Ollama** *(P1)* — `GET /v1/providers/ollama/status` liste les modèles installés et signale l'absence de serveur.

**EF-36 — Comptage d'usage** *(P2)* — Requêtes et jetons par jour et par modèle ; coût estimé (0 € pour local).

### 7.7 Restitution

**EF-37 — Vue d'ensemble** *(P0)* — Volume, répartition du sentiment, courbe 7/30/90 j, top 5 thèmes négatifs et positifs, score de satisfaction, **taux d'escalade**.

**EF-38 — Écran Thèmes** *(P0)* — Liste triable (volume, sentiment moyen, tendance, part `other`) + drill-down avec 3 exemples représentatifs.

**EF-39 — Explorateur** *(P0)* — Recherche plein texte + filtres combinables + pagination. *Acceptation* : recherche avec et sans accents → mêmes résultats.

**EF-40 — Détail d'un retour** *(P0)* — Texte original et analyse côte à côte, avec modèle, version de prompt, source de prédiction et historique des analyses.

**EF-41 — Écran Modèles** *(P1)* — Artefacts actifs/archivés, métriques, comparaison côte à côte, bouton d'activation, lancement d'entraînement.

**EF-42 — Import / export CSV** *(P1)* — Import avec rapport (lus / acceptés / rejetés avec motif) ; export complet.

**EF-43 — Jeu de démonstration** *(P0)* — Une commande génère 5 000 retours synthétiques réalistes et les analyse.

---

## 8. Exigences non fonctionnelles

| Réf. | Domaine | Exigence | Cible mesurable |
|---|---|---|---|
| **ENF-01** | Performance — ingestion | Latence API d'ingestion | p95 < 150 ms |
| **ENF-02** | Performance — analyse | Ingestion → analyse visible (mode local) | p95 < 5 s pour 100 retours |
| **ENF-03** | Performance — analyse | Idem avec escalade LLM local sur 15 % des cas | p95 < 60 s pour 100 retours |
| **ENF-04** | Performance — lecture | Endpoints d'analytique (5 000 retours) | p95 < 400 ms |
| **ENF-05** | Robustesse | Aucune perte de message si le worker s'arrête | 0 perte sur 10 000 retours |
| **ENF-06** | Robustesse | Sorties LLM non conformes | ≥ 99 % de JSON valides après reprises |
| **ENF-07** | Coût | Coût d'exploitation par défaut | **0 €** (local strict) |
| **ENF-08** | Coût | Coût par 1 000 retours en mode BYOK | < 0,20 € (≤ 15 % escaladés) |
| **ENF-09** | Autonomie | Fonctionnement hors réseau | 100 % des fonctions P0 sans Internet |
| **ENF-10** | Portabilité | Installation sans Docker, sans service système, sans cloud | 3 commandes |
| **ENF-11** | Compatibilité | Python | 3.12 (venv `uv`) |
| **ENF-12** | Compatibilité GPU | Kernels CUDA disponibles | `torch.cuda.get_device_capability() == (12, 0)` |
| **ENF-13** | Empreinte GPU | Pic VRAM en fonctionnement | < 7,5 Go sur 8 Go |
| **ENF-14** | Qualité | Couverture de tests `api/` + `worker/` | ≥ 70 %, 0 erreur bloquante `ruff`/`mypy` |
| **ENF-15** | Observabilité | Chaque analyse est traçable | logs JSON + `model_version` + `prompt_version` + `predicted_by` |
| **ENF-16** | Réversibilité | Export complet | CSV en 1 clic |
| **ENF-17** | Accessibilité | Contrastes et navigation clavier | AA sur les 5 écrans |
| **ENF-18** | Documentation | Un tiers peut lancer le projet | README auto-suffisant + GIF + `eval_report` |

---

## 9. Architecture technique détaillée

### 9.1 Déploiement local (sans conteneur)

| Composant | Processus | Commande |
|---|---|---|
| API | `uvicorn` | `uv run api` |
| Worker | processus Python | `uv run worker` |
| Front (dev) | `vite` | `npm run dev` (dossier `web/`) |
| Front (prod locale) | build statique servi par FastAPI | `npm run build` |
| Base | fichier | `data/app.db` |
| Artefacts | fichiers | `models/{run_id}/` |
| LLM local | service Windows Ollama | `ollama serve` |

Trois processus + un service optionnel. Aucun daemon à installer hors Ollama.

### 9.2 Flux de données

```
CSV / API ─▶ validation ─▶ feedback(status=queued) ─▶ claim ─▶ PII ─▶ embedding
   ─▶ routage (0/1/2/3) ─▶ analysis + feedback_topic ─▶ rollups ─▶ interface
                                   │
                                   └─▶ label candidat (si escalade) ─▶ réentraînement
```

### 9.3 Arborescence finale du dépôt

```
feedback-analytics/
├─ CAHIER_DES_CHARGES.md
├─ README.md
├─ pyproject.toml            uv.lock
├─ .env.example              .gitignore        tasks.ps1
├─ data/                                   # gitignoré
│  └─ app.db
├─ models/                                 # gitignoré — artefacts
│  └─ {run_id}/  model.onnx  metrics.json  card.md  config.json
├─ api/
│  ├─ main.py     config.py    db.py
│  ├─ models.py   schemas.py   security.py   errors.py
│  ├─ routers/    feedback.py  topics.py  analytics.py  providers.py
│  │              models_admin.py  training.py  system.py
│  ├─ services/   ingest.py  search.py  analytics.py  crypto.py
│  ├─ migrations/ env.py  versions/
│  └─ tests/
├─ worker/
│  ├─ run.py      pipeline.py   router.py     predictor.py
│  ├─ sentiment.py  topics.py   pii.py        language.py
│  ├─ textutil.py   vector_store.py           aggregate.py
│  ├─ llm/  base.py  registry.py  fake.py  gemini.py  openai_compat.py  ollama.py
│  └─ tests/
├─ ml/
│  ├─ taxonomy_seed.py   generate_demo.py
│  ├─ distill.py         train_sentiment.py   train_reranker.py
│  ├─ fit_prototypes.py  evaluate.py          export_onnx.py
│  └─ data/  golden.csv  dev.csv  test.csv  distilled.csv
├─ docs/
│  ├─ taxonomy.yml       annotation_guide.md  eval_report.md
│  ├─ architecture.png   demo.gif
│  └─ adr/  0001…0015-*.md
└─ web/
   ├─ index.html  vite.config.ts  package.json  tsconfig.json
   └─ src/
      ├─ main.tsx   App.tsx
      ├─ shared/types.ts
      ├─ services/api.ts
      └─ components/ OverviewView  TopicsView  ExplorerView  ModelsView  SettingsView
```

---

## 10. Stack technique

### 10.1 Backend

| Couche | Technologie | Version | Justification | Alternative écartée |
|---|---|---|---|---|
| Runtime | **Python** | 3.12 | Écosystème ML/NLP | 3.15 : pas de wheels `torch` (`C-6`, `ADR-14`) |
| Environnement | **uv** | ≥ 0.5 | Résolution rapide, gestion de la version Python | pip+venv (lent), conda (lourd) |
| API | **FastAPI** | ≥ 0.115 | Async, OpenAPI auto, DI | Flask, Django |
| Serveur | **Uvicorn** | ≥ 0.30 | Standard ASGI | Gunicorn |
| Validation | **Pydantic v2** | ≥ 2.9 | Schémas de sortie LLM = modèles d'API | attrs, dataclasses |
| ORM | **SQLAlchemy 2** (async) | 2.0 | 12 tables, évolutif, portable | sqlite3 brut (conserve A, mais plafonne) |
| Migrations | **Alembic** | ≥ 1.13 | Schéma en évolution pendant la phase ML | `create_all` |
| Driver DB | **aiosqlite** | ≥ 0.20 | Async, zéro installation | psycopg |
| File de jobs | **colonne de statut + reprise** (issu de A) | — | Déjà écrit et testé, zéro dépendance | Redis+Celery/ARQ, Huey |
| HTTP client | **httpx** | ≥ 0.27 | Async, testable via `respx` | requests, aiohttp |
| Reprises | **tenacity** | ≥ 8.3 | Backoff déclaratif (`CF-03`) | boucles maison |
| Chiffrement | **cryptography** (Fernet) | ≥ 42 | Chiffrement authentifié des clés BYOK | AES maison |
| Config | **pydantic-settings** | ≥ 2.4 | `.env` typé, validé au démarrage | `os.getenv` dispersé |

> **Note `ORM`** : A utilise `sqlite3` brut, ce qui suffisait à 6 tables. À 12 tables avec des évolutions pendant la phase ML, SQLAlchemy + Alembic se justifient. **Si le temps presse**, on peut livrer avec `sqlite3` brut : la logique métier et le reste du document sont inchangés (coût du report : ~1,5 jour).

### 10.2 NLP / ML

| Tâche | Technologie | Modèle | Justification |
|---|---|---|---|
| Détection de langue | **lingua-py** | ≥ 2.0 | Meilleur sur textes courts bruités (A avait une version légère : conservée en repli) |
| Embeddings | **sentence-transformers** | `BAAI/bge-m3` (1 024 dims) | Multilingue, excellent en FR ; GPU : 5 000 textes en ~30 s |
| Sentiment | **transformers** + **setfit** | `xlm-roberta-base` ou `microsoft/Multilingual-MiniLM-L12-H384` | Fine-tunable en 2–8 min sur la RTX 5060 |
| **Reranker** | **sentence-transformers** (CrossEncoder) | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Meilleur ratio qualité/effort du projet (§15.5) |
| Entraînement | **torch (CUDA 12.8+)** | ≥ 2.5 | Obligatoire pour sm_120 (`ADR-12`) |
| Export inférence | **optimum + onnxruntime-gpu** | ≥ 1.20 | Inférence du worker sans charger torch |
| Prototypes de thèmes | **scikit-learn** + **numpy** | ≥ 1.5 | Centroïdes : aucun gradient, 5–10 exemples/classe |
| Clustering | **BERTopic** (UMAP + HDBSCAN) | ≥ 0.16 | Référence pour la découverte de thèmes |
| Pseudonymisation | **Presidio** (option) + regex | ≥ 2.2 | A fournit les regex ; Presidio en option |
| Évaluation | **scikit-learn** | ≥ 1.5 | F1 macro, matrices de confusion, calibration |
| LLM local | **Ollama** | — | Qwen3 8B / Llama 3.1 8B — étage ② |
| LLM distant | **BYOK** via httpx | — | Étage ③, adaptateurs portés de B |

### 10.3 Frontend

| Couche | Technologie | Version | Justification |
|---|---|---|---|
| Build | **Vite** | ≥ 6 | SPA locale, démarrage instantané (`ADR-11`) |
| Framework | **React** | 19 | Composants de B réutilisables tels quels |
| Langage | **TypeScript** | 5.7 | Contrat d'API typé |
| UI | **Tailwind CSS** | 4 | Styles utilitaires, aucune dépendance opaque |
| Composants | **lucide-react** | — | Icônes déjà utilisées par B |
| Graphiques | **Recharts** | 2 | Courbes et barres ; à ajouter aux vues de B |
| Requêtes | **TanStack Query** | 5 | Cache, états de chargement, invalidation |
| Tests | **Vitest** | ≥ 2 | Un test de fumée par écran |

**Ce qu'on abandonne de la v1.0** : Next.js 15 (`ADR-11`). Un dashboard local servi par FastAPI n'a besoin ni de SSR, ni de routage serveur, ni d'un second processus Node en développement. Le code de B (4 vues React + Tailwind) est porté tel quel → gain estimé de 3–4 jours.

### 10.4 Qualité et CI

| Outil | Rôle |
|---|---|
| **ruff** | lint + format |
| **mypy** | typage (`strict` sur `worker/` et `api/`) |
| **pytest** + **pytest-asyncio** + **respx** | tests ; `respx` simule les fournisseurs distants |
| **pre-commit** | hooks locaux |
| **GitHub Actions** | `ruff`, `mypy`, `pytest`, `eval --provider fake --assert-thresholds` |
| **Provider `fake`** | exécution sans réseau, déterministe |

---

## 11. Socle matériel et environnement cible

### 11.1 ⚠️ Contrainte matérielle n°1 : Blackwell (sm_120)

La RTX 5060 est une **Blackwell (compute capability 12.0)**. Les wheels PyTorch `cu121`/`cu124` **ne contiennent pas de kernels sm_120** → échec à l'exécution avec `no kernel image is available for execution on the device`. Installer impérativement une build **CUDA 12.8+** et vérifier :

```powershell
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
uv run python -c "import torch; print(torch.__version__, torch.cuda.get_device_capability(), torch.cuda.is_available())"
# attendu : 2.x.x+cu128  (12, 0)  True
```

Si `(12, 0)` n'apparaît pas → **pilote NVIDIA trop ancien**, pas un bug de code. Contrôle intégré à `.\tasks.ps1 gpucheck`.

### 11.2 Budget VRAM (8 Go) — ce qui tient et ce qui ne tient pas

| Modèle | Quantification | VRAM | Tient en VRAM ? | Débit |
|---|---|---|---|---|
| Qwen2.5 7B Instruct | NVFP4 / Q6_K | 4,8 / 7,5 Go | ✅ | 80 / 54 tok/s |
| Llama 3.1 8B Instruct | NVFP4 / Q4_K_M | 5,7 / 6,7 Go | ✅ | 68 / 59 tok/s |
| Qwen3 8B | NVFP4 | 5,7 Go | ✅ | 65 tok/s |
| Gemma 4 E4B | NVFP4 | ~4 Go | ✅ | 116 tok/s |
| Phi-4 14B | NVFP4 | 9,7 Go | ❌ offload | ~15 tok/s |
| Qwen2.5 14B | NVFP4 | 10,0 Go | ❌ offload | ~13 tok/s |

➡️ **Conclusion** : carte « classe 8B ». Les modèles 14B et plus nécessitent un offload CPU qui divise le débit par 4 — inutilisable pour distiller 5 000 retours.

### 11.3 Règles d'exploitation GPU

| Règle | Motif |
|---|---|
| **Un seul modèle résident à la fois** | bge-m3 (~2,3 Go) + encodeur (~1,1 Go) + Qwen3 8B (~5,7 Go) > 8 Go |
| Contexte Ollama à **4 096–8 192** tokens | chaque tranche de 1 k de contexte consomme de la VRAM |
| Embeddings et LLM **séquencés** (jamais en parallèle) | éviter l'OOM et le thrashing |
| Fermer le navigateur pendant les batchs nocturnes | 16 Go de RAM système, pas de VRAM |
| Mode Performance dans OMEN Gaming Hub, secteur branché, châssis surélevé | un portable throttle sur 3 h de charge |
| `ollama.exe` déclaré en « Hautes performances » dans les paramètres graphiques Windows | sinon Optimus route le calcul sur l'iGPU (5 tok/s et `nvidia-smi` vide) |

### 11.4 Budgets de temps (estimatifs sur cette configuration)

| Opération | Durée |
|---|---|
| Fine-tune `xlm-roberta-base`, 1 000 ex., 3 époques, batch 16 | **~2–3 min** |
| Fine-tune `MiniLM-L12`, 5 000 ex. | **~6–8 min** |
| Entraînement du reranker cross-encoder | **~4–6 min** |
| Embeddings bge-m3 sur 5 000 retours | **~30 s** |
| Distillation de 5 000 labels par Qwen3 8B local | **~3–4 h** (une nuit) |
| `evaluate.py` complet sur 6 configurations | ~25 min |
| BERTopic sur 5 000 embeddings | ~1–2 min |

> Ces budgets sont ce qui rend la boucle d'expérimentation viable : **10 à 20 itérations par jour** sur le modèle.

### 11.5 Environnement logiciel

| Élément | Valeur cible |
|---|---|
| OS | Windows 11 (64 bits) |
| CPU | i7-14650HX (16 cœurs / 24 threads) |
| RAM | 16 Go DDR5 — **le point faible** : fermer les applications lourdes pendant les entraînements |
| Stockage | 1 To SSD (modèles HF ≈ 4 Go, artefacts ≈ 500 Mo) |
| GPU | RTX 5060 8 Go GDDR7, Blackwell sm_120 |
| Pilote NVIDIA | récent (support CUDA 12.8+) |
| Python | 3.12 (venv `uv`) — **pas** le 3.15 système |
| Node | ≥ 20 (présent : 24.x) |

---

## 12. Modèle de données

### 12.1 Principes

- **SQL portable** : types simples, JSON en `TEXT` + `json_extract`, horodatage ISO 8601 UTC.
- **Suppression en cascade** sur les tables filles.
- **Historique conservé** : les analyses ne sont jamais écrasées (`CF-02`), les artefacts non plus.
- **Traçabilité ML** : chaque analyse référence une version de modèle et de prompt.

### 12.2 Schéma DDL (SQLite)

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ─────────── Comptes & accès ───────────
CREATE TABLE app_user (
  id            INTEGER PRIMARY KEY,
  email         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'owner' CHECK (role IN ('owner','viewer')),
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE api_key (
  id         INTEGER PRIMARY KEY,
  label      TEXT NOT NULL,
  prefix     TEXT NOT NULL,
  key_hash   TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  revoked_at TEXT
);

-- ─────────── Fournisseurs LLM (BYOK + local) ───────────
CREATE TABLE provider_credential (
  id                INTEGER PRIMARY KEY,
  provider          TEXT NOT NULL
                      CHECK (provider IN ('ollama','gemini','openai_compat','fake')),
  label             TEXT NOT NULL,
  base_url          TEXT,
  model             TEXT NOT NULL,
  api_key_encrypted BLOB,
  key_version       INTEGER NOT NULL DEFAULT 1,
  supports_json     INTEGER NOT NULL DEFAULT 1,
  status            TEXT NOT NULL DEFAULT 'unverified'
                      CHECK (status IN ('unverified','valid','invalid','quota_exceeded')),
  last_check_at     TEXT,
  last_error        TEXT,
  is_default        INTEGER NOT NULL DEFAULT 0,
  created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE UNIQUE INDEX ux_provider_default
  ON provider_credential(is_default) WHERE is_default = 1;

-- ─────────── Sources & retours ───────────
CREATE TABLE source (
  id   INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL DEFAULT 'api'
         CHECK (kind IN ('api','csv','synthetic'))
);

CREATE TABLE feedback (
  id           INTEGER PRIMARY KEY,
  external_id  TEXT,
  source_id    INTEGER REFERENCES source(id),
  content      TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  dedup_key    TEXT NOT NULL,          -- CF-01 : calculé en application
  language     TEXT,
  rating       INTEGER CHECK (rating BETWEEN 1 AND 5),
  customer_ref TEXT,
  metadata     TEXT,
  created_at   TEXT NOT NULL,
  ingested_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  status       TEXT NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued','processing','analyzed','failed','skipped')),
  attempts     INTEGER NOT NULL DEFAULT 0,
  last_error   TEXT,
  embedding    BLOB                    -- float32[1024] normalisé L2
);
CREATE UNIQUE INDEX ux_feedback_dedup ON feedback(dedup_key);
CREATE INDEX ix_feedback_status     ON feedback(status, ingested_at);
CREATE INDEX ix_feedback_created_at ON feedback(created_at);

-- ─────────── Analyses (historisées, CF-02) ───────────
CREATE TABLE analysis (
  id               INTEGER PRIMARY KEY,
  feedback_id      INTEGER NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
  sentiment        TEXT NOT NULL
                     CHECK (sentiment IN ('positive','negative','neutral','mixed')),
  sentiment_score  REAL NOT NULL CHECK (sentiment_score BETWEEN -1 AND 1),
  sentiment_conf   REAL CHECK (sentiment_conf BETWEEN 0 AND 1),
  urgency          TEXT CHECK (urgency IN ('low','medium','high')),
  summary          TEXT,
  predicted_by     TEXT NOT NULL
                     CHECK (predicted_by IN ('heuristic','local','local_rerank',
                                             'llm_ollama','llm_byok')),
  escalated_reason TEXT
                     CHECK (escalated_reason IN ('low_confidence','low_margin',
                                                 'provider_error','manual')),
  provider_id      INTEGER REFERENCES provider_credential(id),
  llm_model        TEXT,
  model_version    TEXT NOT NULL,
  prompt_version   TEXT NOT NULL,
  is_current       INTEGER NOT NULL DEFAULT 1,
  tokens_in        INTEGER,
  tokens_out       INTEGER,
  latency_ms       INTEGER,
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE (feedback_id, model_version, prompt_version)
);
CREATE UNIQUE INDEX ux_analysis_current
  ON analysis(feedback_id) WHERE is_current = 1;
CREATE INDEX ix_analysis_sentiment ON analysis(sentiment, created_at);

-- ─────────── Taxonomie ───────────
CREATE TABLE topic (
  id          INTEGER PRIMARY KEY,
  key         TEXT NOT NULL UNIQUE,
  label       TEXT NOT NULL,
  description TEXT,
  family      TEXT,
  parent_key  TEXT,
  centroid    BLOB,
  support     INTEGER NOT NULL DEFAULT 0,
  is_seed     INTEGER NOT NULL DEFAULT 1,
  status      TEXT NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','merged','archived','proposed')),
  merged_into INTEGER REFERENCES topic(id),
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE feedback_topic (
  feedback_id INTEGER NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
  topic_id    INTEGER NOT NULL REFERENCES topic(id),
  confidence  REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  margin      REAL,
  assigned_by TEXT NOT NULL
                CHECK (assigned_by IN ('centroid','rerank','llm','cluster','manual')),
  PRIMARY KEY (feedback_id, topic_id)
);
CREATE INDEX ix_feedback_topic_topic ON feedback_topic(topic_id);

-- ─────────── Artefacts & entraînement ───────────
CREATE TABLE model_artifact (
  id                    INTEGER PRIMARY KEY,
  kind                  TEXT NOT NULL
                          CHECK (kind IN ('sentiment','topic_reranker','topic_centroids')),
  version               TEXT NOT NULL,
  base_model            TEXT,
  artifact_path         TEXT NOT NULL,
  metrics_json          TEXT,
  hyperparams_json      TEXT,
  train_data_hash       TEXT,
  library_versions_json TEXT,
  is_active             INTEGER NOT NULL DEFAULT 0,
  created_at            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE (kind, version)
);
CREATE UNIQUE INDEX ux_artifact_active
  ON model_artifact(kind) WHERE is_active = 1;

CREATE TABLE training_run (
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued','running','done','failed')),
  config_json TEXT,
  n_train     INTEGER,
  duration_s  INTEGER,
  artifact_id INTEGER REFERENCES model_artifact(id),
  error       TEXT,
  started_at  TEXT,
  finished_at TEXT
);

-- ─────────── Labels (distillation + vérité terrain) ───────────
CREATE TABLE training_label (
  id               INTEGER PRIMARY KEY,
  feedback_id      INTEGER NOT NULL REFERENCES feedback(id) ON DELETE CASCADE,
  field            TEXT NOT NULL CHECK (field IN ('sentiment','topic_key','urgency')),
  value            TEXT NOT NULL,
  origin           TEXT NOT NULL CHECK (origin IN ('human','llm_local','llm_byok')),
  split            TEXT NOT NULL DEFAULT 'train' CHECK (split IN ('train','dev','test')),
  verified         INTEGER NOT NULL DEFAULT 0,
  training_run_id  INTEGER REFERENCES training_run(id),
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  UNIQUE (feedback_id, field)
);
CREATE INDEX ix_label_split ON training_label(split, field);

-- ─────────── Observabilité & évaluation ───────────
CREATE TABLE usage_daily (
  day        TEXT NOT NULL,
  provider   TEXT NOT NULL,
  model      TEXT NOT NULL,
  requests   INTEGER NOT NULL DEFAULT 0,
  tokens_in  INTEGER NOT NULL DEFAULT 0,
  tokens_out INTEGER NOT NULL DEFAULT 0,
  cost_usd   REAL    NOT NULL DEFAULT 0,
  PRIMARY KEY (day, provider, model)
);

CREATE TABLE eval_run (
  id                 INTEGER PRIMARY KEY,
  run_at             TEXT NOT NULL,
  config_key         TEXT NOT NULL,          -- A…F (§15.6)
  provider           TEXT,
  model              TEXT,
  model_version      TEXT,
  prompt_version     TEXT,
  test_set_hash      TEXT NOT NULL,
  n_samples          INTEGER NOT NULL,
  sentiment_macro_f1 REAL,
  topic_accuracy     REAL,
  other_ratio        REAL,
  json_validity      REAL,
  escalation_rate    REAL,
  p95_latency_ms     INTEGER,
  cost_usd           REAL,
  report_path        TEXT
);

CREATE TABLE audit_log (
  id      INTEGER PRIMARY KEY,
  at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  actor   TEXT NOT NULL,
  action  TEXT NOT NULL,
  target  TEXT,
  details TEXT                     -- JSON, sans données sensibles
);
```

### 12.3 Recherche plein texte (FTS5)

```sql
CREATE VIRTUAL TABLE feedback_fts USING fts5(
  content, content='feedback', content_rowid='id',
  tokenize="unicode61 remove_diacritics 2"
);
-- + triggers INSERT / DELETE / UPDATE sur feedback
```
`remove_diacritics 2` ⇒ « livraison » et « livraîson » se retrouvent. Corrige `CF-05`.

### 12.4 Embeddings

- Stockage : `BLOB` = `numpy.float32.tobytes()` (1 024 × 4 = 4 096 octets).
- Vecteurs **normalisés L2** ⇒ cosinus = produit scalaire.
- Matrice en cache mémoire au démarrage du worker, invalidée à l'insertion.

### 12.5 Artefacts sur disque

```
models/{run_id}/
├─ model.onnx          # inférence du worker (onnxruntime-gpu)
├─ metrics.json        # F1, précision/rappel par classe, matrice de confusion
├─ config.json         # hyperparamètres, seed, hash des données
├─ card.md             # carte de modèle : données, limites, usage prévu
└─ tokenizer/          # si nécessaire
```
`models/` est **gitignoré** ; la reproductibilité passe par `config.json` + `train_data_hash`, pas par le binaire.

### 12.6 Portabilité vers PostgreSQL

| Élément SQLite | Équivalent PostgreSQL |
|---|---|
| `INTEGER PRIMARY KEY` | `BIGINT GENERATED ALWAYS AS IDENTITY` |
| `TEXT` + `json_extract` | `JSONB` |
| `BLOB` | `BYTEA` (ou `VECTOR(1024)` avec pgvector) |
| `feedback_fts` | `tsvector` + index GIN |
| Index unique partiel `WHERE is_active=1` | ✅ identique |
| `strftime(...)` | `now()` |

`VectorStore` possède deux implémentations interchangeables (`NumpyVectorStore`, `PgVectorStore`).

---

## 13. Contrat d'API

### 13.1 Conventions

- Base `/v1`, documentation sur `/docs` et `/openapi.json`.
- Auth : `X-API-Key` (ingestion), cookie signé (interface).
- Idempotence : `Idempotency-Key` (UUID), conservé 24 h.
- Pagination : `limit` (défaut 50, max 200) + `cursor`.
- Limitation : 60 req/min en ingestion, 300 en lecture → `429` + `Retry-After`.

### 13.2 Endpoints

| Méthode | Route | Rôle | Auth |
|---|---|---|---|
| `POST` | `/v1/feedback` | Créer un retour | API key |
| `POST` | `/v1/feedback/batch` | Créer 1–500 retours | API key |
| `GET` | `/v1/feedback` | Lister / filtrer / rechercher | Session |
| `GET` | `/v1/feedback/{id}` | Détail + analyse courante + historique | Session |
| `POST` | `/v1/feedback/{id}/reanalyze` | Relancer l'analyse (nouvelle version) | Session |
| `GET` | `/v1/analytics/overview` | Indicateurs principaux + taux d'escalade | Session |
| `GET` | `/v1/analytics/timeseries` | Série temporelle | Session |
| `GET` | `/v1/analytics/quality` | Distribution des confiances, motifs d'escalade | Session |
| `GET` | `/v1/topics` | Thèmes + volumétrie + sentiment | Session |
| `GET` | `/v1/topics/{id}/feedback` | Retours d'un thème | Session |
| `PATCH` | `/v1/topics/{id}` | Renommer / décrire | Session |
| `POST` | `/v1/topics/merge` | Fusionner deux thèmes | Session |
| `POST` | `/v1/topics/discover` | Lancer la découverte de thèmes émergents | Session |
| `GET` | `/v1/models` | Artefacts (actifs et archivés) + métriques | Session |
| `POST` | `/v1/models/{id}/activate` | Activer un artefact | Session |
| `POST` | `/v1/training/distill` | Lancer une distillation (async) | Session |
| `POST` | `/v1/training/{kind}` | Lancer un entraînement (async) | Session |
| `GET` | `/v1/training/runs` | Historique des runs | Session |
| `GET` | `/v1/providers` | Fournisseurs (clés masquées) | Session |
| `POST` | `/v1/providers` | Ajouter un fournisseur | Session |
| `POST` | `/v1/providers/{id}/test` | Tester | Session |
| `DELETE` | `/v1/providers/{id}` | Révoquer | Session |
| `GET` | `/v1/providers/ollama/status` | Modèles Ollama disponibles | Public local |
| `POST` | `/v1/import/csv` | Importer un CSV | Session |
| `GET` | `/v1/export/feedback.csv` | Exporter | Session |
| `GET` | `/v1/usage` | Requêtes / jetons par jour | Session |
| `GET` | `/v1/health` | État API + worker + file + GPU | Public |

### 13.3 Exemples

**Créer un retour**
```http
POST /v1/feedback
X-API-Key: fbk_live_xxx
Idempotency-Key: 7c1a3e9b-...

{
  "content": "Commande arrivée avec 5 jours de retard, aucun message pour prévenir.",
  "source": "enquete-satisfaction",
  "external_id": "resp-88213",
  "rating": 2,
  "created_at": "2026-11-28T09:12:00Z"
}
```
```json
{ "id": 10421, "status": "queued", "deduplicated": false }
```

**Détail d'un retour (avec traçabilité de l'escalade)**
```json
{
  "id": 10421,
  "content": "Commande arrivée avec 5 jours de retard...",
  "status": "analyzed",
  "analysis": {
    "sentiment": "negative", "sentiment_score": -0.72, "sentiment_conf": 0.91,
    "topic_key": "livraison.delais", "topic_confidence": 0.84, "topic_margin": 0.31,
    "urgency": "medium",
    "summary": "Retard de livraison de 5 jours sans information préalable.",
    "predicted_by": "local_rerank",
    "escalated_reason": null,
    "model_version": "sentiment-2026.11.3", "prompt_version": "v2",
    "latency_ms": 61
  },
  "history": [
    { "model_version": "heuristique-v1", "sentiment": "negative", "is_current": 0 }
  ]
}
```

**Vue d'ensemble (avec qualité du routage)**
```json
{
  "period": { "from": "2026-10-30", "to": "2026-11-28" },
  "totals": { "feedback": 4821, "analyzed": 4793, "pending": 24, "failed": 4 },
  "sentiment": { "positive": 0.41, "neutral": 0.22, "negative": 0.31, "mixed": 0.06 },
  "satisfaction_score": 62.4,
  "routing": { "heuristic": 0.0, "local": 0.79, "local_rerank": 0.09,
               "llm_ollama": 0.12, "llm_byok": 0.0, "escalation_rate": 0.12 },
  "top_negative_topics": [
    { "key": "livraison.delais", "label": "Délais de livraison",
      "count": 412, "negative_ratio": 0.83, "trend": "up" }
  ]
}
```

**Lancer un entraînement**
```http
POST /v1/training/sentiment
{ "base_model": "xlm-roberta-base", "epochs": 3, "lr": 2e-5, "seed": 42 }
```
```json
{ "training_run_id": 12, "status": "queued" }
```

### 13.4 Format d'erreur unifié

```json
{ "error": { "code": "validation_error", "message": "Le champ 'content' est requis.",
             "field": "content", "request_id": "req_9f2c…" } }
```

| HTTP | `code` | Cas |
|---|---|---|
| 400 | `bad_request` | Requête malformée |
| 401 | `invalid_api_key` | Clé absente/révoquée |
| 404 | `not_found` | Ressource inexistante |
| 409 | `conflict` | Fusion incohérente, artefact déjà actif |
| 422 | `validation_error` | Schéma invalide, lot trop grand |
| 429 | `rate_limited` | Quota d'ingestion |
| 502 | `provider_error` | Fournisseur en échec après reprises |
| 503 | `degraded_mode` | Aucun étage disponible |

---

## 14. Pipeline d'analyse et routage

### 14.1 Vue d'ensemble

```
feedback (queued)
  ├─1─ Dédoublonnage       dedup_key (CF-01)
  ├─2─ Langue              lingua → fr | en | other
  ├─3─ Pseudonymisation    Presidio/regex → <EMAIL>, <PHONE>, <IBAN>, <NIR>
  ├─4─ Embedding           bge-m3 → float32[1024] normalisé
  ├─5─ Étage ⓪ (repli)     heuristique lexique + note (si aucun artefact)
  ├─6─ Étage ①             encodeur → sentiment + confiance
  │                        centroïdes → top-5 + marge
  │                        reranker → réordonne les 5
  ├─7─ Décision            confiance ≥ τ_sent ET marge ≥ τ_margin → STOP
  ├─8─ Étage ② (Ollama)    résumé + arbitrage, choix parmi les 5 candidats
  ├─9─ Étage ③ (BYOK)      si activé et étage ② indisponible/insuffisant
  ├─10─ Persistance        analysis(is_current) + feedback_topic + usage_daily
  └─11─ Boucle             si escalade → training_label(origin='llm_*', verified=0)
```

### 14.2 Politique de routage

```python
def route(pred: LocalPrediction, cfg: RoutingConfig) -> Decision:
    if pred.sentiment_conf >= cfg.tau_sent and pred.topic_margin >= cfg.tau_margin:
        return Decision(level="local", reason=None)
    if cfg.offline_strict:
        return Decision(level="local", reason="low_confidence")  # on assume
    if ollama_available():
        return Decision(level="ollama", reason="low_confidence")
    if byok_available():
        return Decision(level="byok", reason="low_confidence")
    return Decision(level="local", reason="provider_error")
```

| Paramètre | Valeur initiale | Calibré sur |
|---|---|---|
| `τ_sent` (confiance sentiment) | 0,75 | jeu de validation |
| `τ_margin` (marge thème) | 0,15 | jeu de validation |
| `OFFLINE_STRICT` | `false` | réglage utilisateur |
| `MAX_ESCALATION_RATE` | 0,20 | garde-fou : au-delà, revoir `τ` |

### 14.3 Schéma de sortie LLM

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["topic_key", "sentiment", "urgency", "summary", "language", "flags"],
  "properties": {
    "topic_key":        { "type": "string", "enum": ["<cand1>","…","<cand5>","other"] },
    "sentiment":        { "type": "string", "enum": ["positive","negative","neutral","mixed"] },
    "topic_confidence": { "type": "number", "minimum": 0, "maximum": 1 },
    "urgency":          { "type": "string", "enum": ["low","medium","high"] },
    "summary":          { "type": "string", "maxLength": 200 },
    "language":         { "type": "string", "enum": ["fr","en","other"] },
    "flags":            { "type": "array", "items": { "type": "string",
                          "enum": ["churn_risk","refund_request","bug","praise","support_wait"] } }
  }
}
```

**Validation (`CF-04`)** : contrainte de schéma si `supports_json = 1`, sinon prompt JSON + extraction du premier bloc `{…}` ; validation Pydantic ; 1 tentative de réparation ; puis `provider_error` et escalade.

### 14.4 Paramètres du pipeline

| Paramètre | Valeur |
|---|---|
| `TOPIC_CANDIDATES` | 5 |
| `MIN_CLUSTER_SIZE` | 5 |
| `LLM_MAX_RETRIES` | 2 |
| `LLM_TIMEOUT_S` | 30 |
| `PROMPT_VERSION` | `v2` |
| `MAX_CONTENT_CHARS` | 5 000 |
| `DEDUP_WINDOW_DAYS` | 1 (si pas d'`external_id`) |

### 14.5 Découverte de thèmes émergents

1. `other` des 30 derniers jours (min. 50).
2. BERTopic : UMAP (n_neighbors=15) + HDBSCAN (min_cluster_size=5).
3. Filtrage des clusters ≥ 5 retours.
4. 5 exemples les plus proches du centroïde → le LLM propose `{label, description, key}`.
5. Insertion en `topic.status='proposed'` + audit.
6. Acceptation utilisateur → `active` + réassignation.

---

## 15. Stratégie ML : données, distillation, entraînement, évaluation

### 15.1 Les trois jeux de données — règle absolue

| Jeu | Taille | Origine | Usage | Verrouillage |
|---|---|---|---|---|
| **`train`** | ~5 000 | distillation LLM local + corrections humaines | entraînement | jamais utilisé pour décider |
| **`dev`** | 200 | **annotation humaine** | réglage des seuils, sélection de modèle | réannotable |
| **`test`** | 200 | **annotation humaine** | métriques finales uniquement | 🔒 **jamais regardé avant la fin** |

> ⚠️ Le jeu `test` est le seul qui permette de prétendre à un chiffre honnête. Aucune des trois versions testées n'avait cette séparation — c'est `CF-11`.

**Composition** : 60 % de retours réels (avis publics / jeux de données ouverts, licence compatible), 40 % synthétiques contrôlés, **explicitement étiquetés**. Hash du jeu stocké dans `eval_run.test_set_hash` : toute modification invalide les comparaisons.

### 15.2 Distillation (fabriquer les labels)

```
1. Sélectionner 5 000 retours (variés par source et par longueur)
2. Pour chacun : prompt contraint (JSON Schema) au LLM LOCAL (Ollama)
3. Filtrer :
   - JSON invalide → rejeter
   - confiance < 0,5 → rejeter
   - doublons sémantiques (cosinus > 0,95) → garder un exemplaire
4. Vérification humaine par échantillonnage : 200 labels relus
   → si accord < 85 %, le prompt ou le modèle local n'est pas utilisable
5. Écriture dans training_label(origin='llm_local', split='train')
```

**Pourquoi en local (`ADR-13`)** : aucune condition d'utilisation à négocier, aucun coût, aucune donnée qui sort. Un LLM open-weights comme professeur supprime entièrement le problème juridique d'une distillation via API commerciale.

**Volume vs qualité** : mieux vaut 3 000 labels fiables que 20 000 bruités. Le filtre de confiance et la relecture de 200 échantillons protègent le projet d'un modèle qui apprend les erreurs du professeur.

### 15.3 Entraînement du sentiment

| Hyperparamètre | Valeur de départ |
|---|---|
| Base | `xlm-roberta-base` (ou `MiniLM-L12-H384` si le temps GPU est contraint) |
| Tête | classification 4 classes |
| LR | 2e-5, warmup 10 % |
| Époques | 3 (early stopping sur `dev`) |
| Batch | 16, `max_length` 128 |
| Régularisation | pondération de classes (déséquilibre fréquent) |
| Seed | 42, versionné dans `config.json` |
| Sortie | `model.onnx`, `metrics.json`, `config.json`, `card.md` |

**Attendu** : F1 macro 0,71 → **0,85** (contre le zero-shot sur le même test).

### 15.4 Prototypes de thèmes (aucun gradient)

```
1. Pour chaque thème : moyenne L2-normalisée des embeddings des retours labellisés
2. Stocker dans topic.centroid (BLOB)
3. Prédiction : cosinus sur les 40 centroïdes → top-5 + marge
```
Fonctionne avec **5 à 10 exemples par classe** — c'est pour cela qu'il ne faut surtout pas commencer par une tête de classification à 40 classes avec 200 exemples.

### 15.5 Reranker (le meilleur ratio effort/gain)

```
Entrée  : (texte, description du thème candidat) — 5 paires par retour
Cible   : 1 si le thème est le bon, 0 sinon
Base    : cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
Durée   : ~4–6 min sur la RTX 5060
Gain    : précision top-1 de 0,68 → ~0,78
```

### 15.6 Les 6 configurations évaluées

| Clé | Configuration | Rôle |
|---|---|---|
| **A** | Encodeur pré-entraîné zero-shot | plancher de référence |
| **B** | Encodeur **fine-tuné** + centroïdes | cœur du projet |
| **C** | B + **reranker** | meilleure config locale |
| **D** | LLM local seul (Qwen3 8B) | référence « gros modèle gratuit » |
| **E** | **Hybride** : C avec escalade locale sur les cas incertains | config par défaut |
| **F** | LLM distant BYOK seul (`Fake` en CI) | référence payante |

Tableau cible de `docs/eval_report.md` :

| Config | F1 sentiment | Thème top-1 | % escaladé | Coût/1k | p95 |
|---|---|---|---|---|---|
| A | 0,71 | — | 0 % | 0 € | 40 ms |
| B | **0,85** | 0,68 | 0 % | 0 € | 45 ms |
| C | 0,85 | **0,78** | 0 % | 0 € | 65 ms |
| D | 0,84 | 0,81 | 100 % | 0 € | 1,5 s |
| **E** | **0,86** | **0,82** | **~12 %** | **0 €** | 70 ms |
| F | 0,83 | 0,79 | 100 % | 1,20 € | 1,8 s |

> **La ligne à retenir** : E obtient un meilleur F1 que le LLM distant payant, pour 0 € et 25× moins de latence. C'est le résultat qui justifie tout le projet.

### 15.7 Boucle d'apprentissage actif

```
Routage → escalade sur faible confiance → label LLM stocké (verified=0)
       → l'utilisateur corrige depuis l'interface → verified=1
       → réentraînement hebdomadaire → nouvel artefact → comparaison → activation
```
Chaque cycle doit réduire le taux d'escalade. C'est l'indicateur de santé du système (`/v1/analytics/quality`).

### 15.8 Garde-fous ML

| Risque | Garde-fou |
|---|---|
| Fuite de données (train/test) | Séparation physique, hash vérifié, test verrouillé |
| Surapprentissage | Early stopping sur `dev`, rapport écart train/dev |
| Bruit du professeur | Filtre de confiance + relecture de 200 échantillons |
| Déséquilibre de classes | Pondération + rapport par classe (pas seulement macro-F1) |
| Seuils mal calibrés | Calibration sur `dev`, jamais sur `test` |
| Régression silencieuse | `eval` bloquant en CI sur la config `Fake` |

---

## 16. Conception du mode BYOK

### 16.1 Principe

L'application **ne possède aucune clé**. L'utilisateur enregistre des configurations de fournisseur ; les clés sont chiffrées au repos, jamais renvoyées en clair, jamais journalisées. Un fournisseur `fake` déterministe permet de tout faire tourner sans aucune clé. **Ollama ne nécessite aucune clé** et constitue le fournisseur local par défaut.

### 16.2 Interface `LLMProvider`

```python
class LLMProvider(Protocol):
    name: str
    model: str
    supports_json_schema: bool

    async def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema: type[BaseModel],
        max_tokens: int = 512,
    ) -> tuple[BaseModel, Usage]: ...
```

`Usage` = `{tokens_in, tokens_out, latency_ms, cost_usd}` (0 € pour Ollama/Fake).

### 16.3 Adaptateurs

| Adaptateur | Couvre | Particularité |
|---|---|---|
| `FakeProvider` | tests, CI, démo hors ligne | Réponses fixture déterministes |
| `OllamaProvider` | **étage ②** | `format` = JSON Schema ; gère le premier chargement (lent) |
| `GeminiProvider` | étage ③ | `response_schema` |
| `OpenAICompatibleProvider` | étage ③ | Groq, Mistral, OpenRouter, Azure, DeepSeek, vLLM |

Ajouter un fournisseur = un adaptateur + une ligne dans `registry.py`.

### 16.4 Sécurité des clés

| Aspect | Mise en œuvre |
|---|---|
| Chiffrement au repos | `Fernet(MASTER_ENCRYPTION_KEY)` → `BLOB` ; clé maître en `.env` |
| Rotation | `key_version` incrémenté |
| Exposition | `masked_key` seul (4 premiers + 4 derniers caractères) |
| Journaux | Filtre remplaçant toute clé connue par `***` + test dédié |
| Erreurs | Messages fournisseur tronqués et nettoyés avant persistance |
| Suppression | Ligne et clé effacées ; l'audit conserve l'action, pas le secret |
| Perte de clé maître | Message explicite au démarrage : les clés deviennent illisibles |

### 16.5 Politique de repli

```
③ BYOK (si configuré et activé) → ② Ollama (si joignable) → ① local (assumé) → ⓪ heuristique
Chaque bascule : journal + predicted_by + escalated_reason
```

---

## 17. Interface utilisateur

### 17.1 Écrans

| Écran | Contenu | Actions |
|---|---|---|
| **Vue d'ensemble** (`/`) | Cartes (volume, satisfaction, % négatif, en attente), courbe de sentiment, top 5 thèmes ±, **taux d'escalade**, bandeau d'état (worker, file, GPU, Ollama) | Période 7/30/90 j |
| **Thèmes** (`/topics`) | Tableau (libellé, volume, sentiment moyen, tendance, part `other`), recherche, filtre par famille | Drill-down, renommer, fusionner, découvrir |
| **Explorateur** (`/explore`) | Recherche plein texte, filtres combinables, liste paginée, panneau de détail (texte / analyse / historique) | Rechercher, filtrer, réanalyser, exporter |
| **Modèles** (`/models`) | Artefacts actifs et archivés, métriques, comparaison côte à côte, taux d'escalade par version | Activer, entraîner, distiller, comparer |
| **Réglages** (`/settings`) | Fournisseurs (Ollama / BYOK), taxonomie, import CSV, usage, mode hors ligne strict, zone de danger | Ajouter/tester/révoquer une clé, importer, réinitialiser |

### 17.2 États à couvrir impérativement

- **Vide** : aucun retour → message d'accueil avec la commande `curl` copiable.
- **En cours** : retours `queued` visibles + compteur « n analyses en attente ».
- **Erreur** : retour `failed` cliquable avec motif + bouton « relancer ».
- **Dégradé** : aucun étage LLM disponible → bandeau « analyses en mode local uniquement ».
- **Sans modèle** : aucun artefact → bandeau « heuristique active — entraînez un modèle » avec lien.
- **Chargement** : squelettes (déjà implémentés dans B), jamais de spinner plein écran.

### 17.3 Exigences d'interface

- **UI-01** : toute analyse affichée est cliquable et mène au texte source.
- **UI-02** : modèle, version de prompt **et source de prédiction** consultables dans le détail.
- **UI-03** : aucune clé API affichée en clair après enregistrement.
- **UI-04** : chargement < 1 s avec 5 000 retours.
- **UI-05** : navigation clavier et contrastes AA sur les 5 écrans.
- **UI-06** : les états vides et squelettes de B sont conservés (qualité perçue).

---

## 18. Sécurité, données personnelles et conformité

### 18.1 Principes

| Mesure | Mise en œuvre |
|---|---|
| **Local-first** | Par défaut, **aucune donnée ne quitte la machine** (argument commercial majeur) |
| **Minimisation** | Seuls le contenu et les métadonnées utiles sont stockés |
| **Pseudonymisation avant transfert** | Presidio/regex **avant** tout appel LLM, local ou distant (EF-09) |
| **Mode hors ligne strict** | Réglage interdisant toute sortie réseau (EF-30) |
| **Chiffrement des secrets** | Fernet pour les clés BYOK ; cookies signés |
| **Clés API** | Stockées en `sha256` |
| **Rétention** | `RETENTION_DAYS` (défaut 365) + purge ; suppression par identifiant |
| **Droit à l'effacement** | `DELETE` cascade : `feedback` → `analysis`, `feedback_topic`, `training_label`, FTS |
| **Traçabilité** | `audit_log` pour toute action sensible |
| **Aucune télémétrie** | Pas d'analytics, pas de Sentry cloud, pas de CDN tiers |

### 18.2 Ce qui est envoyé à chaque étage

| Étage | Ce qui sort de la machine | Contenu transmis |
|---|---|---|
| ⓪ ① | rien | — |
| ② Ollama | rien (localhost) | texte pseudonymisé + 5 candidats |
| ③ BYOK | **vers Internet** | texte pseudonymisé + 5 candidats ; **jamais** d'identité, d'email, de téléphone, d'IBAN, de métadonnée libre |

### 18.3 Risques identifiés

| Risque | Mesure |
|---|---|
| Clé BYOK dans les logs | Filtre de log + test unitaire |
| Clé dans une trace d'exception | Nettoyage avant persistance |
| Injection de prompt via le contenu client | Contenu traité comme donnée, jamais concaténé aux instructions ; schéma de sortie contraint |
| Fuite de `.env` | `.gitignore` + `.env.example` seul versionné |
| Fuite d'un artefact de modèle (données d'entraînement mémorisées) | `models/` gitignoré ; la carte de modèle documente les données d'entraînement |
| Accès sans mot de passe | Compte local unique + cookie signé ; **limite assumée** (hors périmètre SSO) |

---

## 19. Tests et évaluation

### 19.1 Pyramide

| Niveau | Périmètre | Outil | Cible |
|---|---|---|---|
| **Unitaire** | Normalisation, `dedup_key`, parsing/validation JSON, seuils, chiffrement, filtre de log, heuristique | pytest | ≥ 70 % |
| **Intégration** | Endpoints, idempotence (`CF-01`), historique d'analyses (`CF-02`), artefacts, providers | pytest + httpx | tous les codes d'erreur |
| **Adaptateurs** | 200 / 429 / 500 / JSON invalide | respx | 100 % des adaptateurs |
| **Routage** | Décision par seuils, escalade, mode hors ligne | pytest | table de décision exhaustive |
| **Bout en bout** | Ingestion → worker → analyse visible | pytest | 1 scénario complet |
| **Front** | Rendu des 5 écrans, états vide/erreur | Vitest | 1 test de fumée |
| **Non-régression ML** | Golden test set | `eval` | **bloquant en CI** |

**Tests conservés de A** (ils sont bons, on ne les réécrit pas) : pas de perte quand le worker meurt, cycle `retry→failed→reanalyze`, **PII jamais transmise** (provider-espion), recherche accents, limites de lot, format 404.

**Tests à ajouter** :
- deux contenus identiques, `external_id` différents → 2 lignes (`CF-01`) ;
- trois ré-analyses → 3 lignes, une seule `is_current` (`CF-02`) ;
- fournisseur lent → timeout respecté (`CF-03`) ;
- JSON invalide → réparation puis escalade (`CF-04`) ;
- mode hors ligne strict → zéro requête sortante ;
- bascule d'artefact → changement de `model_version` sans redémarrage.

### 19.2 CI

```yaml
jobs:
  quality:  ruff check · ruff format --check · mypy
  tests:    pytest --cov · upload coverage
  eval:     eval --provider fake --config E --assert-thresholds
```
Le job `eval` tourne sur `FakeProvider` : déterministe, sans réseau, sans GPU — il valide le **harnais**, pas la qualité du modèle réel (vérifiée manuellement à chaque entraînement).

### 19.3 Métriques et seuils de recette

| Métrique | Définition | Seuil |
|---|---|---|
| **F1 macro sentiment** (config E) | moyenne des F1 des 4 classes, sur `test` | ≥ 0,80 |
| **Exactitude de thème top-1** | thème correct, hors `other` | ≥ 0,75 |
| **Taux de `other`** | part des retours non assignés | ≤ 15 % |
| **Taux d'escalade** | part des retours nécessitant ② ou ③ | ≤ 20 % |
| **Validité JSON** | réponses conformes au schéma | ≥ 99 % |
| **Latence p95** | ingestion → analyse (100 retours, mode local) | < 5 s |
| **Coût / 1 000** | mode local | **0 €** |
| **Couverture de test** | `api/` + `worker/` | ≥ 70 % |
| **Déterminisme** | config B rejouée 3 fois | écart de F1 < 0,01 |

---

## 20. Observabilité et exploitation locale

### 20.1 Journalisation

Logs **structurés JSON** : `timestamp`, `level`, `event`, `feedback_id`, `predicted_by`, `escalated_reason`, `model_version`, `tokens`, `latency_ms`, `request_id`. Corrélation API ↔ worker via `request_id`.

### 20.2 Points de contrôle

| Endpoint | Contenu |
|---|---|
| `GET /v1/health` | `{api, db, queue:{pending}, worker:{last_seen}, ollama:{available, models[]}, gpu:{name, vram_free_mb, capability}}` |
| `GET /v1/analytics/quality` | Distribution des confiances, taux d'escalade, motifs |

Bandeau d'état dans l'interface : worker inactif, file > 100 jobs, aucun fournisseur disponible, VRAM saturée.

### 20.3 Commandes (`tasks.ps1`)

| Commande | Rôle |
|---|---|
| `.\tasks.ps1 gpucheck` | Vérifie `(12, 0)`, VRAM, présence d'Ollama et des modèles |
| `.\tasks.ps1 setup` | venv 3.12, dépendances, base, taxonomie |
| `.\tasks.ps1 seed` | 5 000 retours de démonstration + analyses |
| `.\tasks.ps1 dev` | API + worker + front |
| `.\tasks.ps1 distill [-N 5000]` | Distillation via Ollama |
| `.\tasks.ps1 train sentiment\|reranker\|centroids` | Entraînement + artefact |
| `.\tasks.ps1 eval [--config A..F]` | Évaluation sur le jeu de test |
| `.\tasks.ps1 bench` | Les 6 configurations → `docs/eval_report.md` |
| `.\tasks.ps1 test` | ruff + mypy + pytest |
| `.\tasks.ps1 reset` | Purge base et artefacts (confirmation) |

### 20.4 Sauvegarde

État complet = `data/app.db` + `models/`. Sauvegarde = copie (base en WAL : `VACUUM INTO` ou arrêt des processus).

---

## 21. Planning et jalons

Hypothèse : **12–15 h/semaine**, développement solo. Deux phases distinctes.

### Phase 1 — Socle (5 semaines) : repartir de A, corriger, porter B

| Jalon | Semaine | Contenu | Critère de sortie |
|---|---|---|---|
| **P1-J0** | S1 (½) | `uv venv --python 3.12`, `tasks.ps1 gpucheck`, import du socle A, `.gitignore` (`CF-06`) | `gpucheck` affiche `(12, 0)` |
| **P1-J1** | S1 (½) | Corrections `CF-01`, `CF-02`, `CF-03`, `CF-04` + tests associés | Les 6 nouveaux tests passent |
| **P1-J2** | S2 | Migration SQLAlchemy + Alembic, schéma §12.2 | `alembic upgrade head` sur base vierge |
| **P1-J3** | S2 | Frontend de B porté en Vite/React branché sur l'API, `web/index.html` supprimé | 4 vues fonctionnelles sur données réelles |
| **P1-J4** | S3 | Adaptateurs `gemini` + `openai_compat` portés de B, `ollama`, chiffrement, `/providers` | Test de clé OK, masquage vérifié |
| **P1-J5** | S3–S4 | Centroïdes de thèmes + taxonomie 40 thèmes + mode sans modèle | Dashboard exploitable sans aucun LLM |
| **P1-J6** | S4 | `tasks.ps1` complet, README, ADR, CI verte | Un tiers lance le projet en suivant le README |

### Phase 2 — ML (3 semaines) : ce qui n'existait dans aucun prototype

| Jalon | Semaine | Contenu | Critère de sortie |
|---|---|---|---|
| **P2-J0** | S5 | Golden set 200 `dev` + 200 `test` (annotation humaine) + `evaluate.py` avec les configs A et F | F1 configs A et F mesurés |
| **P2-J1** | S5–S6 | `distill.py` via Ollama sur 5 000 retours (une nuit) + relecture de 200 | Accord humain ≥ 85 % |
| **P2-J2** | S6 | `train_sentiment.py` + artefact + export ONNX + écran Modèles | Config B ≥ 0,83 de F1 |
| **P2-J3** | S7 | `train_reranker.py` + routage à seuils calibrés | Configs C et E mesurés, escalade ≤ 20 % |
| **P2-J4** | S7–S8 | `bench` complet (6 configs), `eval_report.md`, boucle active learning | Tableau §15.6 rempli, CI verte |
| **P2-J5** | S8 | Finition : README final, GIF, cartes de modèle, checklist portfolio | Recette §23 validée |

**Total réaliste : 7 à 8 semaines à temps partiel.**

---

## 22. Risques et mesures de maîtrise

| Réf. | Risque | P | I | Mesure |
|---|---|---|---|---|
| **R-01** | `torch` inutilisable sur Python 3.15 | Élevée | Fort | `uv venv --python 3.12` (`ADR-14`), vérifié au P1-J0 |
| **R-02** | **Kernels sm_120 absents** → `no kernel image` | Élevée | Fort | Build cu128+ (`ADR-12`), `gpucheck` obligatoire avant tout développement ML |
| **R-03** | VRAM insuffisante (8 Go) | Moyenne | Moyen | Budget §11.2, un seul modèle résident, contexte ≤ 8 k |
| **R-04** | Optimus route Ollama sur l'iGPU (5 tok/s) | Moyenne | Moyen | Réglage Windows documenté (§11.3) |
| **R-05** | Throttling thermique sur les batchs longs | Élevée | Faible | Mode Performance, durées §11.4 majorées de 30 % |
| **R-06** | Labels distillés bruités → modèle médiocre | Moyenne | Fort | Filtre de confiance, relecture de 200, écart train/dev surveillé |
| **R-07** | Surapprentissage sur 200 exemples humains | Moyenne | Fort | Distillation pour le volume, early stopping, `test` verrouillé |
| **R-08** | Golden set trop petit → métriques non significatives | Moyenne | Fort | 200 `dev` + 200 `test` minimum, répartis par classe et par thème |
| **R-09** | Qualité de thème insuffisante (trop de `other`) | Moyenne | Fort | Seuil paramétrable, reranker, clusters promus en thèmes |
| **R-10** | Perte de jobs si le worker n'est pas lancé | Moyenne | Fort | File persistante + reprise (déjà testé dans A) + indicateur d'état |
| **R-11** | Performance SQLite sur les agrégations | Faible | Moyen | Index dédiés, rollups, limite documentée (~500 k retours) |
| **R-12** | Dérive des prompts/modèles non détectée | Moyenne | Fort | `model_version` + `prompt_version` + `eval` bloquant en CI |
| **R-13** | Fuite d'une clé BYOK | Faible | Très fort | Filtre de log + test + audit |
| **R-14** | Dérive de périmètre | Élevée | Moyen | §3.2 appliqué strictement, jalons hebdomadaires |
| **R-15** | `bertopic`/`umap` capricieux sous Windows | Moyenne | Faible | Repli `sklearn.cluster.HDBSCAN` + `TruncatedSVD` |
| **R-16** | La migration SQLAlchemy consomme le budget | Moyenne | Moyen | Reportable : rester sur `sqlite3` brut (§10.1), logique métier inchangée |

---

## 23. Livrables et critères de recette

### 23.1 Livrables

| Réf. | Livrable | Emplacement |
|---|---|---|
| **L-01** | Dépôt Git fonctionnel | racine |
| **L-02** | Ce cahier des charges v2.0 | `CAHIER_DES_CHARGES.md` |
| **L-03** | README auto-suffisant + GIF | `README.md`, `docs/demo.gif` |
| **L-04** | Taxonomie 40 thèmes | `docs/taxonomy.yml` |
| **L-05** | Schéma + migrations | `api/migrations/` |
| **L-06** | Module LLM multi-provider (Ollama + BYOK) | `worker/llm/` |
| **L-07** | Pipeline + routeur à 3 étages | `worker/pipeline.py`, `worker/router.py` |
| **L-08** | Chaîne ML (distill, train, éval, export) | `ml/` |
| **L-09** | Au moins 2 artefacts activables + cartes de modèle | `models/`, `api/routers/models_admin.py` |
| **L-10** | Interface 5 écrans (base B) | `web/` |
| **L-11** | Trois jeux de données + guide d'annotation | `ml/data/`, `docs/annotation_guide.md` |
| **L-12** | Rapport d'évaluation 6 configurations | `docs/eval_report.md` |
| **L-13** | Décisions d'architecture | `docs/adr/` |
| **L-14** | Tests + CI verte | `**/tests/`, `.github/workflows/` |
| **L-15** | Scripts d'exploitation | `tasks.ps1` |

### 23.2 Critères de recette (go / no-go)

| Réf. | Critère | Vérification |
|---|---|---|
| **REC-01** | `gpucheck` confirme `(12, 0)` + CUDA disponible | `tasks.ps1 gpucheck` |
| **REC-02** | Installation en ≤ 3 commandes, sans Docker ni cloud | poste vierge |
| **REC-03** | Dashboard exploitable après `seed`, **sans aucun LLM ni modèle** | `seed` puis interface |
| **REC-04** | F1 macro sentiment ≥ 0,80 sur `test` (config E) | `eval --config E` |
| **REC-05** | Taux de `other` ≤ 15 % | `eval` |
| **REC-06** | Taux d'escalade ≤ 20 % | `analytics/quality` |
| **REC-07** | Validité JSON ≥ 99 % | `eval --config F` |
| **REC-08** | 0 perte sur 10 000 retours | test d'intégration |
| **REC-09** | Aucune clé en clair dans l'API ni les logs | test + revue |
| **REC-10** | Aucune PII transmise à un étage LLM | test provider-espion |
| **REC-11** | Mode hors ligne strict : zéro requête sortante | test réseau |
| **REC-12** | Deux ré-analyses n'écrasent pas l'historique | test `CF-02` |
| **REC-13** | Deux contenus identiques, sources distinctes → 2 lignes | test `CF-01` |
| **REC-14** | Bascule d'artefact effective sans redémarrage | test + interface |
| **REC-15** | CI verte (lint, typage, tests, éval `Fake`) | GitHub Actions |
| **REC-16** | Tableau §15.6 renseigné avec des chiffres réels | `docs/eval_report.md` |

---

## 24. Hors périmètre et évolutions

### 24.1 Évolutions naturelles (v3, non planifiées)

| Évolution | Effort | Valeur |
|---|---|---|
| Conteneurisation (`docker-compose.yml`) | ½ j | Portable, démonstration d'outillage |
| PostgreSQL + pgvector | 1 j | Montée en charge, argument « prod-ready » |
| Connecteurs (Zendesk, Google Reviews) | 2 j | Réalisme produit |
| Analyse par aspect | 2 j | Qualité analytique |
| Alertes email / Slack sur pics | ½ j | Usage récurrent |
| Multi-utilisateurs et rôles | 1 j | Usage d'équipe |
| Ré-analyse historique massive par version | ½ j | Maintenance ML |
| Résumé exécutif généré par LLM | 1 j | Effet « wow » |
| Quantification GGUF de l'encodeur | ½ j | Inférence encore plus rapide |

### 24.2 Non-objectifs assumés

Le projet **ne cherche pas** à être déployé, commercialisé, ni à traiter des volumes de production. Ces limites sont écrites dans le README, section « Limites assumées », avec justification.

---

## 25. Annexes

### 25.1 Installation complète (PowerShell, Windows)

```powershell
# 0. Prérequis : Python 3.14/3.15 système, Node >= 20, Git, Ollama (optionnel mais recommande)

# 1. Environnement
pip install uv
cd D:\Projets\feedback-analytics
uv venv --python 3.12 .venv
.\.venv\Scripts\Activate.ps1

# 2. Dependances backend
uv add fastapi "uvicorn[standard]" pydantic pydantic-settings sqlalchemy alembic aiosqlite `
       httpx tenacity cryptography python-multipart aiofiles pandas pyyaml `
       numpy scikit-learn lingua-language-detector tiktoken
uv add --dev pytest pytest-asyncio pytest-cov respx ruff mypy pre-commit

# 3. Dependances GPU (ordre critique - ADR-12)
uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
uv add sentence-transformers transformers setfit optimum onnxruntime-gpu bertopic umap-learn hdbscan

# 4. Verification materielle obligatoire
.\tasks.ps1 gpucheck
# attendu : torch 2.x+cu128 - (12, 0) - True - VRAM libre > 7000 Mo

# 5. Base + taxonomie
uv run alembic upgrade head
uv run python -m ml.taxonomy_seed

# 6. Frontend
cd web; npm install; npm run build; cd ..

# 7. LLM local (optionnel, etage 2)
ollama pull qwen3:8b

# 8. Demonstration
.\tasks.ps1 seed
.\tasks.ps1 dev
# -> http://localhost:8000
```

### 25.2 `.env.example`

```dotenv
# ─── Base (aucun service externe requis) ───
DATABASE_URL=sqlite+aiosqlite:///./data/app.db

# ─── Sécurité ───
SECRET_KEY=change-me
MASTER_ENCRYPTION_KEY=              # Fernet :
                                    # python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"

# ─── Modèles ───
EMBEDDING_MODEL=BAAI/bge-m3
SENTIMENT_BASE_MODEL=xlm-roberta-base
RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
SENTIMENT_MODEL_PATH=               # vide au premier lancement

# ─── Routage à 3 étages ───
DEFAULT_PROVIDER=local              # heuristic | local | ollama | byok
OFFLINE_STRICT=false                # true = aucun appel réseau
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3:8b
TAU_SENT=0.75
TAU_TOPIC_MARGIN=0.15
MAX_ESCALATION_RATE=0.20

# ─── Pipeline ───
PROMPT_VERSION=v2
TOPIC_CANDIDATES=5
MIN_CLUSTER_SIZE=5
LLM_MAX_RETRIES=2
LLM_TIMEOUT_S=30
MAX_CONTENT_CHARS=5000
DEDUP_WINDOW_DAYS=1

# ─── Entraînement ───
TRAIN_SEED=42
TRAIN_MAX_LEN=128
TRAIN_BATCH=16
TRAIN_EPOCHS=3
TRAIN_LR=2e-5

# ─── Exploitation ───
RETENTION_DAYS=365
LOG_LEVEL=INFO
```

### 25.3 Extrait de taxonomie (`docs/taxonomy.yml`)

```yaml
version: 2
families:
  - { key: produit,               label: Produit }
  - { key: livraison,             label: Livraison }
  - { key: prix,                  label: Prix et promotions }
  - { key: service_client,        label: Service client }
  - { key: site_app,              label: Site et application }
  - { key: paiement,              label: Paiement }
  - { key: retour_remboursement,  label: Retour et remboursement }
  - { key: relation_marque,       label: Relation à la marque }

topics:
  - key: livraison.delais
    label: Délais de livraison
    family: livraison
    description: Retard, délai plus long qu'annoncé, absence de suivi, colis non reçu dans les temps.
  - key: livraison.etat_colis
    label: État du colis
    family: livraison
    description: Produit endommagé, emballage abîmé, article manquant, erreur d'article.
  - key: produit.qualite
    label: Qualité produit
    family: produit
    description: Matériaux, finitions, durabilité, conformité à la description.
  - key: service_client.attente
    label: Attente au support
    family: service_client
    description: Temps de réponse, absence de retour, standard téléphonique, chatbot inutile.
  # … 36 autres thèmes
  - key: other
    label: Autre
    description: Retour non rattachable à un thème connu.
    reserved: true
```

### 25.4 Carte de modèle (gabarit `models/{run_id}/card.md`)

```markdown
# Sentiment — encodeur multilingue v2026.11.3

## Usage prévu
Classification de sentiment (4 classes) sur des retours clients courts FR/EN.

## Données d'entraînement
- 4 812 exemples, origine : 4 600 distillés (Qwen3 8B local) + 212 humains vérifiés
- Hash : a3f9…  · split : train 4 812 · dev 200 · test 200 (test verrouillé)

## Métriques (test)
| Classe    | Précision | Rappel | F1 |
|-----------|-----------|--------|----|
| positive  | 0,88      | 0,86   | 0,87 |
| negative  | 0,84      | 0,89   | 0,86 |
| neutral   | 0,79      | 0,73   | 0,76 |
| mixed     | 0,68      | 0,61   | 0,64 |
| **macro** |           |        | **0,78** |

## Limites connues
- Classe `mixed` la moins fiable (peu d'exemples)
- Sarcasme et ironie mal gérés
- Non évalué au-delà du FR/EN

## Environnement
Python 3.12 · torch 2.x+cu128 · transformers 4.x · seed 42
```

### 25.5 Checklist « prêt à publier » (portfolio)

- [ ] README : problème, captures, architecture, démarrage en 3 commandes, **tableau §15.6 avec chiffres réels**, limites assumées
- [ ] GIF de 20 s : `seed` → dashboard → drill-down → écran Modèles
- [ ] `docs/eval_report.md` rempli (6 configurations)
- [ ] Au moins 4 ADR rédigées (ADR-05 local-first, ADR-07 BYOK, ADR-11 Vite, ADR-12 CUDA 12.8)
- [ ] Cartes de modèle dans `docs/`
- [ ] CI verte + badge
- [ ] Aucun secret dans l'historique Git (`git log -p | Select-String "AIza"`)
- [ ] `.gitignore` vérifié : `data/`, `models/`, `.env`, `__pycache__` (`CF-06`)
- [ ] Licence MIT
- [ ] Section « ce que j'ai appris / ce que je ferais différemment »
- [ ] Mention explicite de la **provenance** des composants (§5.3) — la démarche d'audit et de fusion est elle-même un argument

---

**Fin du document — version 2.0**
