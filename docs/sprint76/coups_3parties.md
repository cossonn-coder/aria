# Sprint 76 — tableau coup par coup des 3 parties du 2026-12-09

Analyse ARIA rejouée hors prod (`analyze_game`), à 0,15 s par position (réglage prod) et à 1 s.
Win % du point de vue du joueur qui joue le coup. Précision = `_move_accuracy` (c = 0,20, meilleur coup = 100).
Catégorie = règle de `move_counts`. Partie 2 : colonne chess.com tirée des NAG du PGN (seuls les coups annotés).

## Partie 1 : Udders8 (Nico = blancs)

| Coup | Meilleur (0,15 s) | Win avant → après | Perte | Préc. | Catégorie 0,15 s | Perte 1 s | Catégorie 1 s |
|---|---|---|---|---|---|---|---|
| 1.e4 | e4 | 53.1 → 52.9 | 0.2 | 100 | théorie | 0.0 | théorie |
| 1...c6 | c5 | 47.1 → 46.0 | 1.1 | 81 | théorie | 1.1 | théorie |
| 2.d4 | d4 | 54.0 → 56.6 | 0.0 | 100 | théorie | 1.6 | théorie |
| 2...d5 | g6 | 43.4 → 46.1 | 0.0 | 100 | théorie | 0.2 | théorie |
| 3.Nc3 | e5 | 53.9 → 52.2 | 1.7 | 72 | théorie | 0.0 | théorie |
| 3...a6 | dxe4 | 47.8 → 43.4 | 4.4 | 41 | bon | 3.3 | bon |
| 4.f3 | Bd3 | 56.6 → 54.4 | 2.2 | 65 | bon | 1.7 | excellent |
| 4...e6 | e6 | 45.6 → 44.9 | 0.7 | 100 | meilleur | 0.3 | excellent |
| 5.Be3 | Be3 | 55.1 → 54.2 | 0.9 | 100 | meilleur | 0.5 | meilleur |
| 5...Bb4 | Nf6 | 45.8 → 44.3 | 1.5 | 75 | excellent | 0.4 | excellent |
| 6.Bd3 | Qd2 | 55.7 → 55.0 | 0.7 | 87 | excellent | 0.5 | meilleur |
| 6...Ne7 | c5 | 45.0 → 44.5 | 0.5 | 90 | excellent | 0.1 | excellent |
| 7.Ne2 | Ne2 | 55.5 → 55.4 | 0.1 | 100 | meilleur | 0.0 | meilleur |
| 7...O-O | O-O | 44.6 → 45.8 | 0.0 | 100 | meilleur | 0.0 | excellent |
| 8.O-O | a3 | 54.2 → 54.7 | 0.0 | 100 | excellent | 0.2 | excellent |
| 8...h6 | c5 | 45.3 → 43.0 | 2.3 | 63 | bon | 4.6 | bon |
| 9.a3 | Qe1 | 57.0 → 58.8 | 0.0 | 100 | excellent | 0.0 | meilleur |
| 9...Bd6 | Ba5 | 41.2 → 39.0 | 2.2 | 64 | bon | 2.6 | bon |
| 10.e5 | e5 | 61.0 → 60.6 | 0.4 | 100 | meilleur | 1.1 | meilleur |
| 10...Bc7 | Bc7 | 39.4 → 39.6 | 0.0 | 100 | meilleur | 0.4 | meilleur |
| 11.Ng3 | f4 | 60.4 → 50.1 | 10.3 | 11 | erreur | 10.8 | erreur |
| 11...f6 | c5 | 49.9 → 36.8 | 13.1 | 5 | manqué | 7.6 | manqué |
| 12.f4 | f4 | 63.2 → 61.6 | 1.6 | 100 | meilleur | 0.0 | meilleur |
| 12...Nd7 | c5 | 38.4 → 36.0 | 2.4 | 62 | bon | 2.2 | bon |
| 13.Nce2 | Nce2 | 64.0 → 62.3 | 1.7 | 100 | meilleur | 0.3 | meilleur |
| 13...b5 | Qe8 | 37.7 → 35.6 | 2.1 | 65 | bon | 1.3 | excellent |
| 14.b3 | Kh1 | 64.4 → 58.9 | 5.5 | 32 | imprécision | 5.2 | imprécision |
| 14...Bb7 | Bb6 | 41.1 → 37.6 | 3.4 | 50 | bon | 3.9 | bon |
| 15.c4 | c3 | 62.4 → 53.7 | 8.7 | 16 | imprécision | 9.1 | imprécision |
| 15...Bb6 | dxc4 | 46.3 → 28.7 | 17.6 | 1 | erreur | 18.6 | erreur |
| 16.Qd2 | c5 | 71.3 → 50.7 | 20.6 | 0 | manqué | 22.5 | manqué |
| 16...f5 | dxc4 | 49.3 → 30.0 | 19.3 | 0 | manqué | 20.6 | manqué |
| 17.cxb5 | c5 | 70.0 → 60.3 | 9.7 | 13 | manqué | 9.6 | manqué |
| 17...cxb5 | axb5 | 39.7 → 38.8 | 1.0 | 83 | excellent | 2.7 | bon |
| 18.Rfc1 | Kh1 | 61.2 → 59.4 | 1.9 | 69 | excellent | 3.0 | bon |
| 18...Ba5 | Nb8 | 40.6 → 39.2 | 1.4 | 76 | excellent | 0.0 | excellent |
| 19.b4 | Qb2 | 60.8 → 56.8 | 4.0 | 44 | bon | 3.1 | bon |
| 19...Bb6 | Bc7 | 43.2 → 42.8 | 0.5 | 92 | excellent | 1.8 | excellent |
| 20.Rc3 | Nc3 | 57.2 → 54.1 | 3.1 | 53 | bon | 4.1 | bon |
| 20...Ng6 | Qe8 | 45.9 → 40.7 | 5.1 | 35 | imprécision | 5.2 | imprécision |
| 21.Nh5 | Kh1 | 59.3 → 56.3 | 3.0 | 55 | bon | 4.1 | bon |
| 21...Qh4 | Qh4 | 43.7 → 43.9 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 22.Neg3 | Nhg3 | 56.1 → 55.6 | 0.5 | 90 | excellent | 0.0 | meilleur |
| 22...Ne7 | Qe7 | 44.4 → 38.3 | 6.2 | 28 | imprécision | 4.1 | bon |
| 23.Be2 | Be2 | 61.7 → 60.2 | 1.6 | 100 | meilleur | 2.9 | bon |
| 23...g6 | Rac8 | 39.8 → 24.3 | 15.5 | 2 | erreur | 22.9 | gaffe |
| 24.Nf6+ | Bf2 | 75.7 → 41.8 | 33.9 | 0 | manqué | 38.0 | manqué |
| 24...Nxf6 | Nxf6 | 58.2 → 59.8 | 0.0 | 100 | meilleur | 3.5 | meilleur |
| 25.exf6 | Bf2 | 40.2 → 33.1 | 7.1 | 23 | imprécision | 10.7 | erreur |
| 25...Qxf6 | Nc8 | 66.9 → 63.0 | 3.9 | 46 | bon | 1.7 | excellent |
| 26.Nf1 | a4 | 37.0 → 35.1 | 1.9 | 69 | excellent | 1.4 | excellent |
| 26...Rac8 | Nc8 | 64.9 → 62.5 | 2.4 | 62 | bon | 4.2 | bon |
| 27.Rac1 | h3 | 37.5 → 34.1 | 3.4 | 50 | bon | 3.8 | bon |
| 27...Rxc3 | Rxc3 | 65.9 → 65.0 | 0.9 | 100 | meilleur | 0.0 | meilleur |
| 28.Rxc3 | Rxc3 | 35.0 → 36.6 | 0.0 | 100 | meilleur | 0.8 | meilleur |
| 28...Rc8 | Nc8 | 63.4 → 59.1 | 4.3 | 42 | bon | 6.5 | imprécision |
| 29.g4 | Rxc8+ | 40.9 → 27.8 | 13.1 | 5 | erreur | 13.4 | erreur |
| 29...fxg4 | Rxc3 | 72.2 → 70.5 | 1.7 | 71 | excellent | 3.3 | bon |
| 30.Bxg4 | Rxc8+ | 29.5 → 27.7 | 1.8 | 70 | excellent | 0.7 | meilleur |
| 30...Nf5 | Rc4 | 72.3 → 62.9 | 9.4 | 14 | imprécision | 9.2 | imprécision |
| 31.Bxf5 | Bxf5 | 37.1 → 37.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 31...gxf5 | Qxf5 | 62.5 → 53.7 | 8.8 | 15 | imprécision | 7.6 | imprécision |
| 32.Qg2+ | Rxc8+ | 46.3 → 42.5 | 3.8 | 46 | bon | 4.9 | bon |
| 32...Qg7 | Kh7 | 57.5 → 53.5 | 4.0 | 44 | bon | 5.6 | imprécision |
| 33.Rxc8+ | Rxc8+ | 46.5 → 46.8 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 33...Bxc8 | Bxc8 | 53.2 → 53.0 | 0.2 | 100 | meilleur | 0.0 | meilleur |
| 34.Ng3 | Nd2 | 47.0 → 37.8 | 9.1 | 14 | imprécision | 15.3 | erreur |
| 34...Bxd4 | Bxd4 | 62.2 → 63.3 | 0.0 | 100 | meilleur | 1.7 | meilleur |
| 35.Nxf5 | Nxf5 | 36.7 → 36.0 | 0.7 | 100 | brillant | 2.1 | meilleur |
| 35...Bxe3+ | Qxg2+ | 64.0 → 65.0 | 0.0 | 100 | excellent | 1.3 | meilleur |
| 36.Nxe3 | Nxe3 | 35.0 → 36.0 | 0.0 | 100 | meilleur | 1.7 | meilleur |
| 36...Qxg2+ | Qxg2+ | 64.0 → 64.1 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 37.Kxg2 | Kxg2 | 35.9 → 37.7 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 37...Kg7 | d4 | 62.3 → 60.8 | 1.5 | 75 | excellent | 5.6 | imprécision |
| 38.Kf2 | Kf3 | 39.2 → 37.7 | 1.5 | 75 | excellent | 8.7 | imprécision |
| 38...Kg6 | Kf6 | 62.3 → 64.2 | 0.0 | 100 | excellent | 0.0 | meilleur |
| 39.Ng4 | Nc2 | 35.8 → 22.9 | 12.8 | 6 | erreur | 11.4 | erreur |
| 39...Bd7 | d4 | 77.1 → 18.4 | 58.7 | 0 | manqué | 66.3 | manqué |
| 40.Ne5+ | Ne5+ | 81.6 → 81.0 | 0.7 | 100 | meilleur | 2.4 | meilleur |

## Partie 2 : Danya_1012 (Nico = noirs)

| Coup | Meilleur (0,15 s) | Win avant → après | Perte | Préc. | Catégorie 0,15 s | Perte 1 s | Catégorie 1 s | chess.com |
|---|---|---|---|---|---|---|---|---|
| 1.e4 | e4 | 53.1 → 52.9 | 0.2 | 100 | théorie | 0.0 | théorie |  |
| 1...e5 | c5 | 47.1 → 45.6 | 1.5 | 75 | théorie | 0.5 | théorie |  |
| 2.d4 | Nf3 | 54.4 → 52.3 | 2.1 | 66 | théorie | 3.5 | théorie |  |
| 2...exd4 | exd4 | 47.7 → 49.4 | 0.0 | 100 | théorie | 0.0 | théorie |  |
| 3.c3 | Ne2 | 50.6 → 44.4 | 6.1 | 28 | théorie | 2.4 | théorie |  |
| 3...d5 | Qe7 | 55.6 → 50.8 | 4.8 | 38 | théorie | 1.7 | théorie |  |
| 4.cxd4 | exd5 | 49.2 → 40.8 | 8.4 | 17 | imprécision | 6.8 | imprécision | erreur |
| 4...dxe4 | dxe4 | 59.2 → 58.5 | 0.7 | 100 | meilleur | 0.0 | meilleur |  |
| 5.Nc3 | Nc3 | 41.5 → 41.3 | 0.2 | 100 | meilleur | 0.0 | meilleur |  |
| 5...Nf6 | Nf6 | 58.7 → 58.5 | 0.2 | 100 | meilleur | 0.0 | meilleur |  |
| 6.Bg5 | Bc4 | 41.5 → 39.7 | 1.8 | 70 | excellent | 0.5 | excellent |  |
| 6...Bb4 | Be7 | 60.3 → 56.3 | 3.9 | 45 | bon | 3.0 | bon | imprécision |
| 7.Qa4+ | Bc4 | 43.7 → 40.0 | 3.7 | 47 | bon | 1.9 | excellent |  |
| 7...Nc6 | Nc6 | 60.0 → 46.8 | 13.2 | 100 | meilleur | 0.8 | meilleur | great (!) |
| 8.Bb5 | O-O-O | 53.2 → 39.7 | 13.5 | 5 | manqué | 2.6 | bon | imprécision |
| 8...Bxc3+ | Bxc3+ | 60.3 → 58.9 | 1.3 | 100 | meilleur | 1.7 | meilleur |  |
| 9.bxc3 | bxc3 | 41.1 → 39.7 | 1.3 | 100 | meilleur | 0.7 | meilleur |  |
| 9...Bd7 | Bd7 | 60.3 → 57.5 | 2.8 | 100 | meilleur | 0.0 | excellent |  |
| 10.d5 | Ne2 | 42.5 → 37.1 | 5.4 | 33 | imprécision | 2.4 | bon | erreur |
| 10...Ne5 | Ne5 | 62.9 → 61.7 | 1.2 | 100 | meilleur | 0.0 | meilleur | great (!) |
| 11.Bxd7+ | Bxf6 | 38.3 → 26.7 | 11.6 | 8 | erreur | 10.4 | erreur | erreur |
| 11...Nexd7 | Qxd7 | 73.3 → 61.6 | 11.7 | 8 | manqué | 11.6 | manqué | manqué |
| 12.Ne2 | Ne2 | 38.4 → 38.1 | 0.3 | 100 | meilleur | 0.1 | meilleur |  |
| 12...O-O | O-O | 61.9 → 60.9 | 1.0 | 100 | meilleur | 0.6 | meilleur | great (!) |
| 13.O-O | Qd4 | 39.1 → 37.9 | 1.2 | 79 | excellent | 1.4 | excellent |  |
| 13...Qe7 | Nb6 | 62.1 → 56.6 | 5.5 | 32 | imprécision | 3.9 | bon | erreur |
| 14.Rfe1 | Qd4 | 43.4 → 37.0 | 6.5 | 26 | imprécision | 4.9 | bon | erreur |
| 14...Qe5 | h6 | 63.0 → 62.0 | 1.0 | 82 | excellent | 0.6 | meilleur |  |
| 15.Bf4 | Bf4 | 38.0 → 35.2 | 2.8 | 100 | meilleur | 0.5 | excellent |  |
| 15...Qxd5 | Qxd5 | 64.8 → 64.6 | 0.3 | 100 | meilleur | 0.0 | meilleur |  |
| 16.Rad1 | Red1 | 35.4 → 34.1 | 1.3 | 77 | excellent | 1.4 | excellent | imprécision |
| 16...Qc6 | Nc5 | 65.9 → 55.5 | 10.4 | 11 | erreur | 9.0 | imprécision | erreur |
| 17.Qd4 | Qxc6 | 44.5 → 26.5 | 18.0 | 1 | manqué | 21.4 | gaffe | manqué |
| 17...Nc5 | Nc5 | 73.5 → 75.7 | 0.0 | 100 | meilleur | 1.5 | meilleur |  |
| 18.Qc4 | Qc4 | 24.3 → 21.0 | 3.4 | 100 | meilleur | 4.4 | bon |  |
| 18...b5 | b5 | 79.0 → 80.7 | 0.0 | 100 | meilleur | 0.0 | meilleur |  |
| 19.Nd4 | Qd4 | 19.3 → 18.7 | 0.6 | 90 | excellent | 0.3 | excellent |  |
| 19...bxc4 | bxc4 | 81.3 → 80.4 | 0.9 | 100 | meilleur | 0.3 | meilleur |  |
| 20.Nxc6 | Nxc6 | 19.6 → 19.6 | 0.0 | 100 | meilleur | 1.2 | meilleur |  |
| 20...Nd3 | Nd3 | 80.4 → 80.1 | 0.2 | 100 | meilleur | 0.6 | meilleur |  |
| 21.Ne7+ | Ne7+ | 19.9 → 18.7 | 1.1 | 100 | meilleur | 0.5 | excellent |  |
| 21...Kh8 | Kh8 | 81.3 → 81.0 | 0.3 | 100 | meilleur | 0.8 | meilleur |  |
| 22.Bxc7 | Bg5 | 19.0 → 18.4 | 0.6 | 89 | excellent | 2.5 | meilleur |  |
| 22...Nxe1 | Rfe8 | 81.6 → 81.2 | 0.3 | 94 | excellent | 1.9 | excellent |  |
| 23.Rxe1 | Rxe1 | 18.8 → 20.0 | 0.0 | 100 | meilleur | 2.1 | meilleur |  |
| 23...Rfe8 | Rfe8 | 80.0 → 81.0 | 0.0 | 100 | meilleur | 1.1 | meilleur |  |
| 24.Nf5 | Nf5 | 19.0 → 18.9 | 0.2 | 100 | meilleur | 0.5 | meilleur |  |
| 24...Nd5 | e3 | 81.1 → 81.0 | 0.2 | 98 | excellent | 0.7 | meilleur |  |
| 25.Bg3 | Ba5 | 19.0 → 16.3 | 2.8 | 57 | bon | 1.8 | excellent |  |
| 25...Nxc3 | Nxc3 | 83.7 → 83.0 | 0.8 | 100 | meilleur | 0.2 | excellent |  |
| 26.Nd6 | Kf1 | 17.0 → 15.4 | 1.6 | 72 | excellent | 0.3 | meilleur |  |
| 26...Re7 | Re7 | 84.6 → 83.4 | 1.2 | 100 | meilleur | 0.1 | meilleur |  |
| 27.a3 | h4 | 16.6 → 16.2 | 0.4 | 93 | excellent | 0.7 | meilleur |  |
| 27...Kg8 | e3 | 83.8 → 82.9 | 0.9 | 84 | excellent | 1.9 | excellent |  |

## Partie 3 : Skecek (Nico = blancs)

| Coup | Meilleur (0,15 s) | Win avant → après | Perte | Préc. | Catégorie 0,15 s | Perte 1 s | Catégorie 1 s |
|---|---|---|---|---|---|---|---|
| 1.e4 | e4 | 53.1 → 52.9 | 0.2 | 100 | théorie | 0.0 | théorie |
| 1...c6 | c5 | 47.1 → 46.0 | 1.1 | 81 | théorie | 1.1 | théorie |
| 2.d4 | d4 | 54.0 → 56.6 | 0.0 | 100 | théorie | 1.6 | théorie |
| 2...d6 | g6 | 43.4 → 42.6 | 0.8 | 86 | excellent | 3.7 | bon |
| 3.Nc3 | f4 | 57.4 → 56.3 | 1.1 | 81 | excellent | 0.0 | meilleur |
| 3...Nd7 | g6 | 43.7 → 42.0 | 1.7 | 71 | excellent | 0.0 | excellent |
| 4.Be3 | f4 | 58.0 → 55.0 | 3.1 | 54 | bon | 2.7 | bon |
| 4...e5 | e5 | 45.0 → 45.0 | 0.0 | 100 | meilleur | 2.4 | bon |
| 5.Nf3 | g4 | 55.0 → 54.7 | 0.3 | 96 | excellent | 2.5 | bon |
| 5...Qc7 | Ngf6 | 45.3 → 42.6 | 2.7 | 58 | bon | 3.4 | bon |
| 6.Bc4 | g4 | 57.4 → 54.7 | 2.7 | 58 | bon | 1.0 | excellent |
| 6...Ngf6 | Be7 | 45.3 → 39.4 | 5.9 | 29 | imprécision | 3.8 | bon |
| 7.O-O | Ng5 | 60.6 → 52.0 | 8.6 | 16 | imprécision | 7.9 | imprécision |
| 7...Be7 | b5 | 48.0 → 45.1 | 2.8 | 56 | bon | 3.7 | bon |
| 8.dxe5 | a4 | 54.9 → 51.4 | 3.5 | 49 | bon | 4.8 | bon |
| 8...dxe5 | dxe5 | 48.6 → 50.2 | 0.0 | 100 | meilleur | 1.3 | meilleur |
| 9.Qe2 | a4 | 49.8 → 47.0 | 2.8 | 56 | bon | 5.2 | imprécision |
| 9...Nc5 | b5 | 53.0 → 34.0 | 19.0 | 0 | erreur | 19.9 | erreur |
| 10.Bxf7+ | Bxf7+ | 66.0 → 65.1 | 0.9 | 100 | brillant | 1.0 | brillant |
| 10...Kxf7 | Kxf7 | 34.9 → 33.8 | 1.2 | 100 | meilleur | 0.0 | meilleur |
| 11.Bxc5 | Bxc5 | 66.2 → 66.7 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 11...h6 | h6 | 33.3 → 30.9 | 2.3 | 100 | meilleur | 2.7 | bon |
| 12.Bxe7 | Bxe7 | 69.1 → 68.3 | 0.7 | 100 | meilleur | 0.8 | excellent |
| 12...Qxe7 | Qxe7 | 31.7 → 31.3 | 0.3 | 100 | meilleur | 0.1 | meilleur |
| 13.h3 | h3 | 68.7 → 68.7 | 0.0 | 100 | meilleur | 0.1 | meilleur |
| 13...Rd8 | Re8 | 31.3 → 30.2 | 1.0 | 82 | excellent | 2.3 | bon |
| 14.Rfd1 | Rad1 | 69.8 → 70.4 | 0.0 | 100 | excellent | 0.7 | meilleur |
| 14...Rxd1+ | Bd7 | 29.6 → 27.2 | 2.4 | 62 | bon | 2.3 | bon |
| 15.Rxd1 | Rxd1 | 72.8 → 70.8 | 1.9 | 100 | meilleur | 0.4 | meilleur |
| 15...Nh5 | Bd7 | 29.2 → 24.9 | 4.3 | 42 | bon | 3.5 | bon |
| 16.Qc4+ | Qc4+ | 75.1 → 74.6 | 0.6 | 100 | meilleur | 0.0 | meilleur |
| 16...Be6 | Be6 | 25.4 → 23.4 | 2.0 | 100 | meilleur | 2.1 | bon |
| 17.Nxe5+ | Nxe5+ | 76.6 → 76.3 | 0.3 | 100 | meilleur | 1.0 | meilleur |
| 17...Kg8 | Kg8 | 23.7 → 22.9 | 0.8 | 100 | meilleur | 0.4 | meilleur |
| 18.Qd4 | Qd4 | 77.1 → 77.3 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 18...Nf4 | Qg5 | 22.7 → 21.6 | 1.1 | 81 | excellent | 0.0 | excellent |
| 19.Nd3 | Nd3 | 78.4 → 77.8 | 0.6 | 100 | meilleur | 0.0 | meilleur |
| 19...Rd8 | Rd8 | 22.2 → 23.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 20.Qe5 | Qe5 | 76.5 → 76.6 | 0.0 | 100 | meilleur | 0.8 | meilleur |
| 20...Ng6 | Ng6 | 23.4 → 23.3 | 0.1 | 100 | meilleur | 0.3 | meilleur |
| 21.Qg3 | Qg3 | 76.7 → 76.4 | 0.3 | 100 | meilleur | 0.0 | meilleur |
| 21...Qf6 | Qf6 | 23.6 → 21.2 | 2.4 | 100 | meilleur | 0.9 | meilleur |
| 22.f4 | f4 | 78.8 → 76.1 | 2.8 | 100 | meilleur | 0.9 | meilleur |
| 22...Bc4 | Bc4 | 23.9 → 22.7 | 1.3 | 100 | meilleur | 0.9 | meilleur |
| 23.f5 | f5 | 77.3 → 76.6 | 0.7 | 100 | meilleur | 0.4 | meilleur |
| 23...Nh4 | Bxd3 | 23.4 → 20.0 | 3.4 | 50 | bon | 1.4 | excellent |
| 24.Rd2 | Kh2 | 80.0 → 78.8 | 1.3 | 78 | excellent | 0.1 | excellent |
| 24...Bxd3 | b5 | 21.2 → 19.3 | 2.0 | 68 | excellent | 0.1 | meilleur |
| 25.cxd3 | cxd3 | 80.7 → 79.8 | 0.9 | 100 | meilleur | 0.0 | meilleur |
| 25...b5 | b5 | 20.2 → 19.1 | 1.1 | 100 | meilleur | 1.0 | excellent |
| 26.Rf2 | Kh2 | 80.9 → 81.9 | 0.0 | 100 | excellent | 0.2 | meilleur |
| 26...a5 | a5 | 18.1 → 17.9 | 0.2 | 100 | meilleur | 1.2 | meilleur |
| 27.Ne2 | Ne2 | 82.1 → 82.7 | 0.0 | 100 | meilleur | 0.6 | excellent |
| 27...c5 | Qxb2 | 17.3 → 16.5 | 0.8 | 86 | excellent | 1.2 | excellent |
| 28.Nf4 | e5 | 83.5 → 83.7 | 0.0 | 100 | excellent | 0.7 | excellent |
| 28...c4 | a4 | 16.3 → 16.8 | 0.0 | 100 | excellent | 1.7 | excellent |
| 29.Ne6 | Nd5 | 83.2 → 84.9 | 0.0 | 100 | excellent | 0.0 | excellent |
| 29...Rxd3 | Re8 | 15.1 → 10.1 | 5.1 | 35 | imprécision | 5.9 | imprécision |
| 30.Qb8+ | Qb8+ | 89.9 → 90.7 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 30...Kh7 | Kh7 | 9.3 → 8.9 | 0.3 | 100 | meilleur | 0.9 | meilleur |
| 31.Nf8+ | Nf8+ | 91.1 → 91.6 | 0.0 | 100 | meilleur | 0.3 | meilleur |
| 31...Qxf8 | Kg8 | 8.4 → 7.8 | 0.6 | 90 | brillant | 0.0 | brillant |
| 32.Qxf8 | Qxf8 | 92.2 → 92.3 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 32...Rd1+ | Rd7 | 7.7 → 6.7 | 1.0 | 83 | excellent | 0.0 | excellent |
| 33.Rf1 | Kh2 | 93.3 → 91.5 | 1.8 | 69 | excellent | 0.5 | excellent |
| 33...Rxf1+ | Rd3 | 8.5 → 6.6 | 1.9 | 68 | excellent | 1.1 | excellent |
| 34.Kxf1 | Kxf1 | 93.4 → 94.0 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 34...b4 | b4 | 6.0 → 5.8 | 0.2 | 100 | meilleur | 1.0 | excellent |
| 35.Qc8 | f6 | 94.2 → 93.5 | 0.7 | 88 | excellent | 1.0 | excellent |
| 35...g5 | h5 | 6.5 → 2.5 | 4.1 | 44 | bon | 2.5 | bon |
| 36.Qxc4 | Qd7+ | 97.5 → 95.0 | 2.5 | 60 | bon | 0.0 | excellent |
| 36...h5 | Kg7 | 5.0 → 2.5 | 2.5 | 60 | bon | 0.0 | excellent |
| 37.Qc7+ | Qf7+ | 97.5 → 97.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 37...Kh6 | Kg8 | 2.5 → 2.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 38.Qxa5 | f6 | 97.5 → 94.2 | 3.3 | 51 | bon | 1.4 | excellent |
| 38...g4 | g4 | 5.8 → 5.6 | 0.2 | 100 | meilleur | 0.0 | excellent |
| 39.Qxb4 | Qxb4 | 94.4 → 94.3 | 0.1 | 100 | meilleur | 0.0 | meilleur |
| 39...gxh3 | Kg5 | 5.7 → 4.3 | 1.4 | 76 | excellent | 0.1 | excellent |
| 40.gxh3 | gxh3 | 95.7 → 95.3 | 0.4 | 100 | meilleur | 0.0 | meilleur |
| 40...Kg5 | Nxf5 | 4.7 → 2.5 | 2.3 | 63 | bon | 0.0 | meilleur |
| 41.Qe7+ | Qe7+ | 97.5 → 97.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 41...Kf4 | Kf4 | 2.5 → 2.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 42.Qxh4+ | Qxh4+ | 97.5 → 97.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 42...Ke5 | Ke5 | 2.5 → 2.6 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 43.Qxh5 | a3 | 97.4 → 97.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 43...Kxe4 | Kf6 | 2.5 → 2.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 44.Qg5 | f6 | 97.5 → 97.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 44...Kd3 | Ke5 | 2.5 → 2.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 45.f6 | f6 | 97.5 → 97.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 45...Kc2 | Kc2 | 2.5 → 2.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 46.f7 | f7 | 97.5 → 97.5 | 0.0 | 100 | meilleur | 0.0 | meilleur |
| 46...Kxb2 | Kb1 | 2.5 → 2.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 47.f8=Q | Qd2+ | 97.5 → 97.5 | 0.0 | 100 | excellent | 0.0 | excellent |
| 47...Kxa2 | Kc3 | 2.5 → 2.5 | 0.0 | 100 | excellent | 0.0 | excellent |
