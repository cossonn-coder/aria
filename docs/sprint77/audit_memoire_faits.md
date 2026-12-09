# Sprint 77 — audit : mémoire de faits, « retiens X » (dette #17)

Déclencheur : axe 2 de `docs/amelioration/2026-12-09.md`, 2 👎 du 2026-12-02
(`tg_6895898630_7797`, `_7800`). Palace lu en lecture seule le 2026-12-09.

## 1. Ce qui s'est passé

| Heure (UTC) | Nico | ARIA |
|---|---|---|
| 18:17 | « code de l'échiquier grenoblois 8426, retiens le. » | « Je ne peux pas enregistrer ce code… note-le ailleurs » (sans citer `/consigne`) |
| 18:28 | « c'est quoi le code de jonas » | « Aucune information sur un code de Jonas… tu veux dire 8426 ? » |
| 18:30 | « tu viens de me dire que tu peux pas retenir… » | « Je ne peux pas écrire dans ma mémoire à long terme » |

## 2. Où le fait a atterri (palace, lecture seule)

- `aria_conversation` : le tour utilisateur de 18:17 y est. C'est par là qu'ARIA retrouve 8426 à 18:28.
  Mais l'analyst ne relit que les `max_history_turns` derniers tours
  (`execution/routers/llm_router.py:252`, `bridge.load_conversation_history`). Le fait sort de la fenêtre
  au bout de quelques échanges.
- `aria_episodic` : **absent**. Seul l'échange de 18:30 y est (il cite 8426). L'écriture épisodique n'a
  lieu que si un intent est résolu (`llm_router.py:411-413`, `memory_write SKIPPED reason=no_intent_resolved`).
  Le message de 18:17 n'en a pas eu. Le rappel par le sens (`retrieve_memories`) ne peut donc pas le retrouver.
- `aria_semantic` : **vide**, 0 consigne et 0 fait. `/consigne` n'a jamais servi en prod.

Conclusion : aujourd'hui, un fait dicté en langage naturel survit seulement le temps de la fenêtre
d'historique, et seulement s'il n'y a pas d'intent.

## 2b. Ce qui est réellement stocké et retrouvé (vérifié le 2026-12-09)

Nico pensait que « tout ce que j'écris est stocké dans le palace et retrouvable ». C'est presque vrai :

- **Stocké** : chaque message va dans `aria_conversation`. Il va aussi dans `aria_episodic` quand un intent
  est résolu, ce qui est le cas de presque tous les messages : 8 tours absents de l'épisodique
  [n=970 tours utilisateur depuis le 2026-11-01, hors messages qui commencent par « [ »]. Ce sont tous
  des messages courts : « test », « trop long », « et pour le dessert ? », et les deux messages du code.
- **Retrouvé par le sens** : seul `aria_episodic` est interrogé (`retrieve_memories`, top 4, distance < 0,8).
  `aria_conversation` n'est relu que dans l'ordre chronologique (derniers tours).
- **Test** : `retrieve_memories("quel est le code de l'échiquier grenoblois")` remonte en tête (distance 0,415)
  l'échange de 18:30. Il contient 8426 par hasard, dans la réponse d'ARIA. Le message d'origine, lui,
  n'est pas en épisodique. Notebook déjà utilisé de fait : « La perceuse sans fil est dans le carton 162,
  au cellier » (`aria_conversation`).

Donc le trou n'est pas le stockage en général. Il y en a deux :
(1) les messages sans intent ne sont pas écrits en épisodique, alors qu'un fait court ressemble justement à ça ;
(2) la règle fixe fait répondre « je ne peux pas retenir ». Le fait n'est donc ni confirmé ni garanti au rappel.

## 3. Code existant réutilisable

| Élément | Où | État |
|---|---|---|
| `write_semantic_fact(fact, subject, source, extra)` | `memory/writer.py:297-321` | Livré, testé (`tests/memory/test_writer.py:136`), **0 caller prod**. Wing / room / type structurels après `extra` (invariant W4). |
| `write_consigne` / `delete_consigne` | `memory/writer.py:326-351` | Modèle à suivre : doc_id rendu, suppression par id. |
| `bridge.load_consignes()` | `memory/mempalace_bridge.py:357-391` | Lecture non vectorielle par `wing` + `type`, tri par timestamp. Modèle pour `load_facts`. |
| `bridge.retrieve_semantic(query, n)` | `memory/mempalace_bridge.py:209-245` | Rappel vectoriel sur tout `aria_semantic`, sans filtre de type. |
| Section « [Profil utilisateur stable] » | `cognition/context_builder.py:74-78`, `_build_semantic_section` | Appelée à chaque requête analyst (hors `skip_memory`) : top 5 vectoriel d'`aria_semantic`. Un fait écrit y remonterait sans code neuf, **si** la requête lui ressemble. |
| Règles fixes + consignes en tête de contexte | `llm_router.py:61-77` (`ARIA_RULES`, `_rules_block`), `:349-350` | Injection intégrale des consignes à chaque requête analyst. |
| Commandes `/consigne`, `/consignes` | `interfaces/telegram_interface.py:625-653`, `interfaces/meta_commands.py:689-727` | Modèle pour `/faits`, `/oublie N`. |
| Classifieur par règles déterministes | `cognition/cognitive_classifier.py:408-…` (règles 1 à 3, avant le LLM) | Point d'entrée d'une règle « retiens ». |
| Table opération → router | `core/kernel.py:55-73` | Une ligne par opération. |

## 4. Écarts et risques

- **Règle fixe contradictoire** : `ARIA_RULES` (`llm_router.py:63`) dit « tu ne peux ni écrire… dans ta
  mémoire ». Elle reste vraie pour le LLM (règle « Ne JAMAIS faire écrire la mémoire par un agent ou un
  client LLM »). Mais la ligne `/consigne` (`:65`) devra citer aussi le nouveau déclencheur, sinon ARIA
  continuera de dire « note-le ailleurs ».
- **Doublon possible** : si les faits sont injectés en entier en tête (comme les consignes), le top 5
  vectoriel de `context_builder` les répète. Le cas existe déjà pour les consignes, qui sont dans le même
  wing, mais il est invisible puisque le wing est vide.
- **Faux positifs d'une règle « retiens »** : « tu te souviens de… ? » est une question, pas un ordre.
  Il faut une règle sur l'impératif (« retiens », « mémorise », « note que », « souviens-toi que »),
  pas sur le verbe seul.
- **Lien implicite** : « code de Jonas » ne retrouvera « code de l'échiquier grenoblois » que si Nico
  l'a dit. Aucune déduction : c'est hors de portée et hors scope.
- **Palace prod** : on n'ajoute que des écritures neuves dans un wing vide. Pas de migration, pas de
  recalcul : le calibrage faible s'applique.
