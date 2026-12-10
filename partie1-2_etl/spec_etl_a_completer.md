# Spécifications du pipeline ETL – Forums Reddit santé

Ethan Lavogez

## 0. Paramètres de la fonction `etl()`
| Paramètre | Rôle | Valeur par défaut |
|---|---|---|
| `date_extraction` | Date à charger (AAAA-MM-JJ) = nom du sous-dossier à lire | aucune (obligatoire) |
| `path_input` | Dossier racine des extractions (un sous-dossier par date) | `../data` |
| `path_output` | Dossier de sortie où se trouve `posts_reddit.csv` | `output` |
| `log_path` | Fichier de log | `log/etl.log` |

## 1. Extraction
- Fichiers lus : tous les `*.csv` de `path_input/date_extraction/` (un fichier par forum, nombre variable selon les jours : 1 à 7).
- Colonnes ajoutées (et d'où viennent-elles) :
  - `forum` : nom du fichier sans la date (`addiction_2026-01-05.csv` → `addiction`, `forum1.csv` → `forum1`), via `Path.stem` ;
  - `date_extraction` : nom du dossier.
- Anomalies à détecter (et niveau de log associé) :
  - dossier de la date absent → exception, journalisée en ERROR par `etl()`, l'ETL s'arrête ;
  - aucun fichier CSV dans le dossier → WARN ;
  - fichier illisible ou incomplet → WARN, fichier ignoré, on continue avec les autres ;
  - séparateur `;` au lieu de `,` → corrigé à la lecture (détection du séparateur).

## 2. Transformation
| Règle | Pourquoi | Fonction pandas envisagée |
|---|---|---|
| Harmonisation des noms de colonnes | Les sources peuvent varier (majuscules, espaces) | `df.columns.str.lower().str.strip()` |
| Typage des dates et des compteurs | Comparer et trier les dates ; compteurs entiers même avec des valeurs manquantes | `pd.to_datetime(..., errors="coerce")`, `pd.to_numeric(...).astype("Int64")` |
| Lignes rejetées | Sans `id_post` ou sans date, une ligne n'est ni identifiable ni datable | `dropna(subset=["id_post", "date_heure_post"])` + WARN avec le nombre de lignes rejetées |
| Dé-duplication intra-extraction | Un même post peut apparaître deux fois dans un lot | `sort_values("date_extraction")` puis `drop_duplicates("id_post", keep="last")` |

## 3. Chargement (logique incrémentale)
- Fichier cible : `output/posts_reddit.csv`.
- Règle de fusion avec l'existant : concaténer l'existant (s'il existe) et le nouveau lot, puis dédoublonner sur `id_post` ; `id_post` toujours lu en texte (`dtype={"id_post": str}`).
- Quelle version garder quand un `id_post` existe déjà ? Pourquoi ? La plus récente (extraction la plus récente) : les compteurs (commentaires, réactions) évoluent, on veut l'état le plus à jour.
- Que doit-il se passer si on relance deux fois la même date ? Rien ne change : 0 nouvelle ligne, fichier identique (ETL idempotent).

## 4. Logs
| Événement | Niveau | Message type |
|---|---|---|
| Début / fin de l'ETL | INFO | `Début de l'ETL pour 2026-01-06` / `Fin de l'ETL pour 2026-01-06 : 2274 nouvelles lignes` |
| Dossier d'extraction absent | ERROR | `Dossier introuvable : ../data/2026-01-11` |
| Fichier illisible | WARN | `Fichier illisible ignoré : xxx.csv (raison)` |
| Aucune ligne nouvelle pour un forum | WARN | `stopbullying : aucune ligne nouvelle` |

## 5. Jeu de test (`data_test/`)
- Cas couverts par chaque fichier :
  - 2020-01-01/forum1.csv : premier chargement (posts 1 à 5), séparateur `;` ;
  - 2020-01-02/forum1.csv : chargement incrémental, le post 5 est déjà présent (doublon inter-dates) ;
  - 2020-01-03/forum1.csv : posts 9 et 10 déjà présents, 11 à 15 nouveaux ;
  - 2020-01-03/forum2.csv : nouveau forum, plusieurs fichiers pour une même date.
- Pièges repérés :
  - séparateur `;` dans 2020-01-01/forum1.csv → on corrige (détection du séparateur à la lecture), on ne l'ignore pas ;
  - noms de fichiers sans date (`forum1.csv`) → `nom_forum()` doit gérer les deux formats ;
  - posts présents dans plusieurs extractions → dédoublonnage sur `id_post`, on garde l'extraction la plus récente.
- Résultat attendu après les 3 extractions : 22 posts uniques (15 pour forum1, 7 pour forum2), 2 forums.

## 6. Fonctions
| Fonction | Entrée | Sortie | Fichier |
|---|---|---|---|
| `etl()` | `date_extraction`, `path_input`, `path_output`, `log_path` | dict `{"statut": ..., "nouvelles_lignes": ...}` | `etl_pipeline.py` |
| `extract_data()`, `transform_data()`, `load_data()` | extract : dossier de la date, `date_extraction`, logger ; transform : DataFrame brut ; load : DataFrame propre + fichier de sortie | extract : DataFrame + `{forum: lignes lues}` ; transform : DataFrame propre ; load : `{forum: posts nouveaux}` | `etl_functions.py` |
| `get_logger()` | `log_path` | un `logging.Logger` (fichier + console) | `log_functions.py` |
