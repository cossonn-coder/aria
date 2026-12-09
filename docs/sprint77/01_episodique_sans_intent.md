# Sprint 77 — tronçon 01 : écrire l'épisodique même sans intent

À lire avant : `CLAUDE.md`, `docs/sprint77/00_etat.md`, `docs/sprint77/audit_memoire_faits.md` (§ 2 et 2b).

## Objectif

Tout message traité par l'analyst (`LLMExecutionRouter`) est écrit dans `aria_episodic`, même quand aucun
intent n'est résolu. Ainsi un message court (« code X 8426, retiens le », « test ») devient retrouvable par
le sens via `retrieve_memories`.

## Code concerné (vérifié le 2026-12-09)

`execution/routers/llm_router.py`, étape 10 du pipeline (vers les l. 407-430) :

```python
if intent is None:
    log.info("memory_write SKIPPED reason=no_intent_resolved")
else:
    try:
        write_interaction(text=..., intent_id=intent.id, intent_name=intent.name, source="llm_execution_router")
        ...
```

`write_interaction` (`memory/writer.py:62`) range l'échange dans la room `intent_id`.
`retrieve_memories` (`memory/mempalace_bridge.py`, vers la l. 149) **exclut la room `general`**.

## Comportement attendu

- Sans intent, `write_interaction` est appelée quand même, avec une room fixe dédiée (par exemple
  `sans_intent`, définie comme constante dans `llm_router.py`). Ce n'est jamais `general`, sinon le rappel l'ignore.
  `intent_name` reste absent.
- Avec intent : comportement inchangé.
- Même politique non bloquante (try / except + `log.exception`) que l'existant. Log `memory_write OK`
  avec la room, à la place de `SKIPPED`.

## Tests

Dans `tests/execution/test_llm_execution_router.py` (suivre les fixtures existantes) : un test nominal.
Pipeline sans intent résolu → `write_interaction` appelée une fois, avec la room dédiée.
Adapter un test existant qui affirmerait le `SKIPPED` s'il y en a un (grep `no_intent_resolved`).

## Hors scope

- Pas de rattrapage des anciens messages absents de l'épisodique.
- Ne pas toucher `retrieve_memories`, ni le filtre de la room `general`.
- Rien sur « retiens » (tronçon 02).

## Critère de fin

`pytest tests/ -q` vert. Diff limité à `llm_router.py` et à son test.
