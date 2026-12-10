# Sprint 79

**Phase** : à concevoir (`/conception sprint 79`), sujet à choisir par Nico.
**Branche** : à créer à l'ouverture.

## Dettes ouvertes par le sprint 78

| # | Dette | Constat | Piste |
|---|---|---|---|
| 78-1 | Deux grilles de cadence | `level._cadence` (ligne de rang) ignore le champ `cadence` et dit « classique » ; filtres = `game_cadence` (« longue ») | Faire lire `cadence` par `level.category`, unifier les seuils |
| 78-2 | Révision pions non rejouée en live | Pions, signe échiquéen et moyennes par ouverture/couleur validés par tests seuls | Envoyer une partie et `/precision cp` |

Dettes 76-x et 77-x (76-5 et 77-3 = runs live incomplets) : `docs/sprint78/00_etat.md`.
Antérieures : `docs/sprint76/00_etat.md`, `docs/sprint75/00_etat.md`, `docs/sprint70/00_etat.md`.
Retours 👎 non traités : lancer `/amelioration`.
