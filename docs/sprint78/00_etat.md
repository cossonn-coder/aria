# Sprint 78

**Phase** : à concevoir (`/conception sprint 78`), sujet à choisir par Nico.
**Branche** : à créer à l'ouverture.

## Dettes ouvertes par les sprints 76 et 77

| # | Dette | Constat | Piste |
|---|---|---|---|
| 76-1 | « Meilleur » si perte ≤ 0,5 | Rapproche les excellents de chess.com ; +0,3 pt de précision au plus [n=3 parties] | Arbitrage § 8.2 de `docs/sprint76/audit_chesscom_3parties.md` |
| 76-2 | Échelle des erreurs | Pas de correction fiable [n=3 parties] | Parties annotées NAG (export chess.com) pour recaler |
| 76-3 | Nom d'ouverture | La table s'arrête parfois avant l'ECO de l'en-tête | Préférer l'ECO de l'en-tête, ou garder la règle |
| 76-4 | Durée d'analyse | 1 s par position, piste non mesurée | Remesurer sur plus de parties |
| 76-5 | Run live 76 incomplet | Points 3 (`/precision`, `/ouvertures`) et 4 (logs) non joués | `docs/sprint76/02_run_live.txt` |
| 77-1 | Doublon faits / consignes | Injectés en entier et aussi remontés dans le top 5 « [Profil utilisateur stable] » (`context_builder.py:74`) | Filtrer `retrieve_semantic` ou retirer l'appel |
| 77-2 | Lien implicite | « code de Jonas » → échiquier grenoblois impossible sans que Nico l'ait dit | Hors scope |
| 77-3 | Run live 77 non joué | « retiens X », `/faits`, `/oublie N`, room `sans_intent` validés par tests seuls | `docs/sprint77/03_run_live.txt` |

Dettes 75-1 à 75-7 (75-4 fermée, 75-7 = théorie incomplète) : `docs/sprint76/00_etat.md`. 74-x : `docs/sprint75/00_etat.md`.
Antérieures : `docs/sprint70/00_etat.md`. Retours 👎 non traités (4 depuis le 2026-12-02) : lancer `/amelioration`.
