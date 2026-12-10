# Sprint 80

**Phase** : à concevoir (`/conception sprint 80`), sujet à choisir par Nico.
**Branche** : à créer à l'ouverture.

## Dettes ouvertes par le sprint 79

| # | Dette | Constat | Piste |
|---|---|---|---|
| 79-1 | Pluriel « 1 parties » | Bloc ⏱️ de `/parties temps` : « [1 parties avec pendule sur 5] » | Accorder au singulier dans `meta_commands` |
| 79-2 | LLM généraliste invente des coups | Run live 13:33 : la réponse LLM avoue avoir « inventé des lignes, des coups et des mats » dans ses deux réponses précédentes (questions d'échecs hors analyse Stockfish) | Auditer les échanges `jeux echecs` passés au LLM : contexte fourni, consigne anti-invention |

Constat du sprint 79 (pas une dette) : sur les parties perdues au temps, 130 coups de 20 s ou plus sur 157
étaient des coups où « un coup simple suffisait » [17 parties avec pendule, lecture prod 2026-12-10].

Dette 78-1 (deux grilles de cadence) toujours ouverte, 78-2 soldée au run live 79 : `docs/sprint79/00_etat.md`.
Dettes 76-x et 77-x (76-5 et 77-3 = runs live incomplets) : `docs/sprint78/00_etat.md`.
Antérieures : `docs/sprint76/00_etat.md`, `docs/sprint75/00_etat.md`, `docs/sprint70/00_etat.md`.
Retours 👎 non traités : lancer `/amelioration`.
