# Sprint 77 — tronçon 02 : « retiens X » = fait garanti, `/faits`, `/oublie N`

À lire avant : `CLAUDE.md` (règles d'architecture 1 à 6), `docs/sprint77/00_etat.md`, `docs/sprint77/audit_memoire_faits.md`.
Modèle à suivre de bout en bout : les consignes du sprint 56 (`/consigne`).

## Objectif

Quand Nico écrit « code de l'échiquier grenoblois 8426, retiens le », ARIA écrit le fait dans `aria_semantic`
et confirme. Ensuite, à chaque question passée à l'analyst, tous les faits retenus sont en tête du contexte.
« quel est le code de l'échiquier grenoblois ? » répond alors 8426, même des jours plus tard.

## 1. Classifieur : opération `FACT_STORE`

- `cognition/cognitive_context.py` : ajouter `FACT_STORE = "fact_store"` à `CognitiveOperation`.
- `cognition/cognitive_classifier.py`, `classify_operation` : nouvelle règle déterministe, avant la règle 2 (URL).
  Elle s'écrit sous forme d'une fonction `detect_fact_store(message) -> bool` testable seule.
  - Déclencheurs, à l'impératif, accents tolérés : « retiens », « mémorise », « note que », « note bien »,
    « souviens-toi que ». Exemples positifs : « code de l'échiquier grenoblois 8426, retiens le. »,
    « retiens que la perceuse est dans le carton 162 », « mémorise : rdv dentiste le 12 ».
  - Exemples négatifs : une question finissant par « ? » (« tu te souviens du code ? », « tu retiens quoi ? ») ;
    « je retiens que… » (première personne) ; un PGN (déjà capté avant, règle 1b).
- `core/kernel.py`, `_ROUTING_TABLE` : `FACT_STORE` → `"llm_router"`.

## 2. Extraction du fait

Fonction pure, par exemple `extract_fact(message) -> str` à côté de `detect_fact_store`. Elle retire le
déclencheur et ses pronoms (« retiens le / la / les / ça », « retiens que », « mémorise : »…), puis la
ponctuation et les espaces en bord. Le reste est gardé **tel quel**, sans reformulation ni LLM (décision du 00_etat).
« code de l'échiquier grenoblois 8426, retiens le. » → « code de l'échiquier grenoblois 8426 ».
Si le reste est vide (« retiens ça »), le handler répond qu'il n'y a rien à retenir et n'écrit rien.

## 3. Écriture et lecture (règles 1 et 2)

- Écriture : `memory/writer.py`, `write_semantic_fact(fact, subject="faits", source="telegram")`. Elle existe déjà
  (l. 297) mais ne rend pas le doc_id : la faire retourner `doc_id`, comme `write_consigne`. Ajouter
  `delete_fact(doc_id)` sur le modèle de `delete_consigne` (l. 348).
- Lecture : `memory/mempalace_bridge.py`, `load_facts()` sur le modèle exact de `load_consignes` (l. 357-391).
  Filtre `{"$and": [{"wing": "aria_semantic"}, {"type": "semantic_fact"}]}`, tri par timestamp croissant.
  Retour `[{"id", "text", "timestamp"}]`.

## 4. Handler dans `llm_router.py`

- `LLMExecutionRouter.execute` (vers les l. 175-196) : si `operation == FACT_STORE`, appeler un handler dédié et
  retourner `{"text": …}` sans passer par `_run_pipeline` (pas d'intent, pas d'agent, pas de LLM).
- Le handler extrait le fait, appelle `write_semantic_fact`, relit `load_facts()` pour donner le numéro et
  répond : `Retenu : « <fait> » (fait n° N). Liste : /faits`. Il écrit aussi les deux tours de conversation
  (`write_conversation_turn`, comme l'étape « Historique conversationnel » du pipeline), pour que l'échange
  reste dans l'historique. Log `fact_store id=<doc_id>`.

## 5. Injection en tête de contexte

- `_rules_block(consignes)` (l. 71-77) prend aussi les faits. Après les consignes, une section
  `[Faits retenus par Nico]`, une ligne par fait : `N. (AAAA-MM-JJ) <texte>`. La section est omise s'il n'y a
  pas de fait. Appel vers la l. 349 : `self.mempalace_bridge.load_facts()`.
- `ARIA_RULES` (l. 61-68) :
  - garder la 1re règle (le LLM n'écrit rien lui-même) ;
  - ajouter : « Pour qu'un fait soit retenu, Nico écrit « retiens … » (liste : /faits, retrait : /oublie N).
    Ne réponds jamais que tu ne peux pas retenir une information : indique-lui cette formule. » ;
  - ajouter : « Les faits retenus ci-dessous sont sûrs : utilise-les pour répondre. ».
  Ce n'est pas le prompt AnalystAgent (`agents/analyst_agent.py`), auquel on ne touche pas.

## 6. Commandes `/faits` et `/oublie N`

Sur le modèle de `/consignes` et de `/consigne retire N` :
- `interfaces/meta_commands.py` : entrées `COMMANDS["faits"]` et `COMMANDS["oublie"]`, textes (liste numérotée
  datée, « Aucun fait retenu. », « Oublié : « … » », « Pas de fait N. Liste : /faits », rappel de syntaxe).
  Les handlers sont enregistrés automatiquement par la boucle de `telegram_interface.py:205`.
- `interfaces/telegram_interface.py` : `_cmd_faits` et `_cmd_oublie`, calqués sur `_cmd_consignes` et
  `_cmd_consigne` (l. 625-653). Lecture par `self.bridge.load_facts`, suppression par `delete_fact`.

## Tests (cas nominal, calibrage faible)

- `detect_fact_store` / `extract_fact` : les exemples positifs et négatifs ci-dessus (un test paramétré).
- `classify_operation("code de l'échiquier grenoblois 8426, retiens le.")` → `FACT_STORE`, sans appel LLM.
- Writer : `write_semantic_fact` rend un doc_id ; `delete_fact` supprime par id (fixtures de `tests/memory/test_writer.py`).
- Bridge : `load_facts` filtre et trie (modèle des tests de `load_consignes`).
- Router : `FACT_STORE` → `write_semantic_fact` appelé avec le fait extrait, réponse « Retenu : … (fait n° 1) ».
  `_rules_block` avec un fait → la section `[Faits retenus par Nico]` contient le texte.
- Meta-commandes : texte de `/faits` (un fait, aucun fait).

## Hors scope

- Dette 77-1 (doublon dans « [Profil utilisateur stable] ») : ne pas toucher `context_builder`.
- Pas de reformulation LLM, pas de déduction de lien (« code de Jonas »).
- Ne pas modifier `soul.md`, le prompt AnalystAgent ni les consignes.

## Critère de fin

`pytest tests/ -q` vert. Le test garde-fou `tests/agents/test_analyst_prompt_guard.py` passe sans modification.
