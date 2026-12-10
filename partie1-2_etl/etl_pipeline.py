"""Pipeline ETL incrémental des forums Reddit : la fonction etl() orchestre les étapes."""
from datetime import datetime
from pathlib import Path

import pandas as pd

from etl_functions import extract_data, load_data, transform_data
from log_functions import get_logger


def ajouter_csv(df: pd.DataFrame, fichier: Path) -> None:
    """Ajoute des lignes à un CSV sans jamais l'écraser (en-tête seulement à la création)."""
    if df.empty:
        return
    fichier.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(fichier, mode="a", header=not fichier.exists(), index=False)


def etl(date_extraction: str, path_input: str = "../data", path_output: str = "output",
        log_path: str = "log/etl.log") -> dict:
    logger = get_logger(log_path)

    debut = datetime.now()
    id_execution = debut.strftime("%Y%m%d-%H%M%S-%f")[:-3]  # horodaté à la milliseconde
    statut, message_erreur = "succès", ""
    nb_lues = nb_transformees = nb_chargees = 0
    lignes_lues, par_forum = {}, {}

    logger.info(f"Début de l'ETL pour {date_extraction} (exécution {id_execution})")

    try:
        # Extraction
        df_brut, lignes_lues = extract_data(Path(path_input) / date_extraction, date_extraction, logger)
        nb_lues = len(df_brut)
        logger.info(f"{len(lignes_lues)} fichier(s) lu(s), {nb_lues} lignes au total")

        # Transformation
        df = transform_data(df_brut)
        nb_transformees = len(df)
        if nb_lues - nb_transformees:
            logger.warning(f"{nb_lues - nb_transformees} ligne(s) écartée(s) (sans id_post ou sans date, ou en double)")

        # Chargement
        par_forum = load_data(df, Path(path_output) / "posts_reddit.csv")
        nb_chargees = sum(par_forum.values())

        for forum, n in par_forum.items():
            if n == 0:
                logger.warning(f"{forum} : aucune ligne nouvelle")

        logger.info(f"Fin de l'ETL pour {date_extraction} : {nb_chargees} nouvelle(s) ligne(s)")

    except Exception as e:
        # l'ETL ne plante pas : on trace l'erreur
        statut, message_erreur = "erreur", str(e)
        logger.error(f"Échec de l'ETL pour {date_extraction} : {e}")

    finally:
        fin = datetime.now()
        sortie = Path(path_output)

        # une ligne par exécution
        ajouter_csv(pd.DataFrame([{
            "id_execution": id_execution,
            "date_extraction": date_extraction,
            "date_debut": debut.strftime("%Y-%m-%d %H:%M:%S"),
            "date_fin": fin.strftime("%Y-%m-%d %H:%M:%S"),
            "duree_secondes": round((fin - debut).total_seconds(), 3),
            "statut": statut,
            "message_erreur": message_erreur,
            "nb_lignes_lues": nb_lues,
            "nb_lignes_transformees": nb_transformees,
            "nb_lignes_chargees": nb_chargees,
        }]), sortie / "chargement.csv")

        # une ligne par forum
        forums = sorted(set(lignes_lues) | set(par_forum))
        ajouter_csv(pd.DataFrame([{
            "id_execution": id_execution,
            "date_extraction": date_extraction,
            "forum": forum,
            "nb_lignes_lues": lignes_lues.get(forum, 0),
            "nb_lignes_chargees": par_forum.get(forum, 0),
        } for forum in forums]), sortie / "historique_chargement.csv")

    return {"statut": statut, "nouvelles_lignes": nb_chargees,
            "id_execution": id_execution, "message": message_erreur}
