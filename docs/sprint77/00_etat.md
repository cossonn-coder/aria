# Sprint 77 — mémoire de faits : « retiens X » durable (dette #17)

**Phase** : clos le 2026-12-09 sur demande de Nico (tag `sprint-77`), run live 03 non joué.
**Branche** : `feat/sprint77-memoire-faits`, créée depuis `main`. Le sprint 76 reste ouvert sur sa branche, run live en attente.
**Docs** : `audit_memoire_faits.md`.
**Origine** : axe 2 de `docs/amelioration/2026-12-09.md` (2 👎 du 2026-12-02).

## Constat

Un fait dicté (« code de l'échiquier grenoblois 8426, retiens le ») n'est gardé que dans la fenêtre
d'historique de conversation. Rien n'est écrit dans `aria_episodic` (pas d'intent résolu), et `aria_semantic` est vide.
`write_semantic_fact` existe mais n'a aucun caller. Presque tout le reste est bien stocké : 8 messages absents
de l'épisodique [n=970 tours depuis le 2026-11-01]. Détail : `audit_memoire_faits.md`.

## Décisions arrêtées

- Critère de Nico (2026-12-09) : « quel est le code de l'échiquier grenoblois ? » doit répondre 8426, plus tard, sans contexte récent.
- Périmètre (Nico, 2026-12-09) : les deux volets. (1) Tout message passé à l'analyst est écrit en épisodique, même sans intent.
  (2) « retiens X » devient un fait garanti, relu à chaque question, et géré par `/faits` et `/oublie N`.
- Texte stocké tel quel, sans le mot déclencheur. Raison : le critère est rempli sans reformulation, pas d'appel LLM et aucun risque d'invention.
- `/oublie` (Nico, 2026-12-09, arbitrage pendant le tronçon 02) : sans argument, reste la remise à zéro de la conversation ;
  `/oublie N` (N entier) retire le fait n° N de `/faits` via `delete_fact`. Raison : `/oublie` existait déjà (reset).
- Relecture : tous les faits en tête de contexte, comme les consignes (délégué par Nico). Raison : le rappel par le sens peut manquer
  une question reformulée (top 5 vectoriel) ; une liste courte coûte peu de tokens. À revoir au-delà d'environ 100 faits.

## Conception (validée par Nico le 2026-12-09)

Volet 1, tronçon 01 : dans `llm_router.py` (étape 10, l. 411-430), sans intent, `write_interaction` est appelée quand même,
avec une room fixe qui ne vaut pas `general` (`retrieve_memories` exclut cette room, `mempalace_bridge.py:149`).

Volet 2, tronçon 02 :
- Classifieur : règle déterministe, avant la règle URL et la règle « message court ». Elle porte sur l'impératif
  (« retiens », « mémorise », « note que », « souviens-toi que »), pas sur une question finissant par « ? ».
  Elle produit une nouvelle opération `FACT_STORE`, routée vers `llm_router` dans `core/kernel.py`.
- Handler `FACT_STORE` : retire le déclencheur du texte, appelle `write_semantic_fact(fact, subject="faits")`
  (seule écriture) et rend `{"text": "Retenu : « … » (fait n° N). Liste : /faits"}`.
- Lecture : `bridge.load_facts()`, sur le modèle de `load_consignes`. Section « [Faits retenus par Nico] »
  numérotée et datée, ajoutée par `_rules_block`.
- `ARIA_RULES` : on garde « tu ne peux pas écrire ta mémoire » (vrai pour le LLM). On ajoute « Pour qu'un fait
  soit retenu, Nico écrit « retiens … » ; liste /faits », et l'interdiction de répondre « je ne peux pas retenir ».
  Ce n'est pas le prompt AnalystAgent : le test garde-fou n'est pas concerné.
- Commandes `/faits` et `/oublie N` : `delete_fact` dans le writer, sur le modèle de `/consigne`.

Tronçon 03 : run live par Nico.

## Tronçons

| # | Kickoff | Contenu | État |
|---|---|---|---|
| 01 | `01_episodique_sans_intent.md` | `llm_router` étape 10 : écriture épisodique sans intent, room dédiée | ✅ room `sans_intent` (`NO_INTENT_ROOM`), 696 verts |
| 02 | `02_faits_retenus.md` | `FACT_STORE`, `load_facts`, section des faits retenus, `ARIA_RULES`, `/faits`, `/oublie N` | ✅ `/oublie N` surcharge `/oublie` (arbitrage Nico), 713 verts |
| 03 | `03_run_live.txt` | Nico : retiens, `/faits`, rappel, `test`, question non enregistrée, `/oublie` | ⏳ non joué à la clôture (dette 77-3) |

Dette fermée par le sprint (si le run live confirme) : #17 (premier caller de `write_semantic_fact`).

## Dettes ouvertes par le sprint

| # | Dette | Piste |
|---|---|---|
| 77-1 | Doublon : les faits et consignes injectés en entier remontent aussi dans le top 5 vectoriel « [Profil utilisateur stable] » (`context_builder.py:74`) | Filtrer `retrieve_semantic` ou retirer l'appel si gênant |
| 77-2 | Lien implicite (« code de Jonas » → échiquier grenoblois) impossible sans que Nico l'ait dit | Hors scope |

## §REPRISE

Tronçon 01 fait (2026-12-09) : sans intent, `write_interaction` écrit dans la room `sans_intent`.
Trois tests adaptés (ils affirmaient l'absence d'écriture).

Tronçon 02 fait (2026-12-09) : règle 1e `detect_fact_store` / `extract_fact` (classifieur),
`FACT_STORE` → `llm_router._store_fact` (`write_semantic_fact(subject="faits")`, rend désormais le doc_id),
`load_facts`, section `[Faits retenus par Nico]` dans `_rules_block`, 2 règles dans `ARIA_RULES`, `/faits`.
`/oublie` surchargé selon l'arbitrage de Nico : sans argument = reset de conversation (inchangé), `/oublie N` = `delete_fact`.
Clos le 2026-12-09 sur demande de Nico, sans run live : `03_run_live.txt` reste à jouer (dette 77-3), #17 fermée sous cette réserve.
