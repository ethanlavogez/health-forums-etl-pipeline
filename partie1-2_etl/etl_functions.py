"""Fonctions d'extraction, de transformation et de chargement.

Une fonction = un rôle. Chacune se teste seule dans une console Python.
"""
import re
from pathlib import Path

import pandas as pd

COLONNES_OBLIGATOIRES = {"id_post", "date_heure_post"}
COLONNES_ENTIERES = ["nb_commentaires", "nb_reactions"]


def nom_forum(fichier: Path) -> str:
    """'ADHD_2026-01-06.csv' -> 'ADHD' ; 'forum1.csv' -> 'forum1'."""
    return re.sub(r"_\d{4}-\d{2}-\d{2}$", "", fichier.stem)


def extract_data(dossier: Path, date_extraction: str, logger) -> tuple[pd.DataFrame, dict]:
    """Lit tous les CSV d'une extraction.

    Renvoie (données empilées avec les colonnes forum et date_extraction,
             {forum: nombre de lignes lues}).
    """
    if not dossier.exists():
        raise FileNotFoundError(f"Dossier introuvable : {dossier}")  # etl() le journalisera en ERROR

    fichiers = sorted(dossier.glob("*.csv"))
    if not fichiers:
        logger.warning(f"Aucun fichier CSV dans {dossier}")
        return pd.DataFrame(), {}

    morceaux, lignes_lues = [], {}
    for fichier in fichiers:
        forum = nom_forum(fichier)
        try:
            with open(fichier, encoding="utf-8") as f:
                entete = f.readline()
            sep = ";" if entete.count(";") > entete.count(",") else ","  # détecte le séparateur
            df = pd.read_csv(fichier, sep=sep, dtype={"id_post": str})

            colonnes = set(df.columns.str.lower().str.strip())
            manquantes = COLONNES_OBLIGATOIRES - colonnes
            if manquantes:
                raise ValueError(f"colonnes manquantes : {manquantes}")
        except Exception as e:
            logger.warning(f"Fichier illisible ignoré : {fichier.name} ({e})")
            continue

        df["forum"] = forum
        df["date_extraction"] = date_extraction
        morceaux.append(df)
        lignes_lues[forum] = len(df)
        logger.info(f"{fichier.name} : {len(df)} lignes lues")

    if not morceaux:
        logger.warning(f"Aucun fichier lisible dans {dossier}")
        return pd.DataFrame(), {}

    return pd.concat(morceaux, ignore_index=True), lignes_lues


def transform_data(df: pd.DataFrame) -> pd.DataFrame:
    """Nettoie une extraction :
    1. noms de colonnes en minuscules, sans espace
    2. date_heure_post en date-heure (pd.to_datetime, errors="coerce")
    3. suppression des lignes sans id_post ou sans date
    4. compteurs en entiers (pd.to_numeric(...).astype("Int64"))
    5. dédoublonnage sur id_post en gardant l'extraction la plus récente
    """
    if df.empty:
        return df
    df = df.copy()

    # 1. noms de colonnes
    df.columns = df.columns.str.lower().str.strip().str.replace(" ", "_")

    # 2. dates (valeur invalide -> NaT)
    df["date_heure_post"] = pd.to_datetime(df["date_heure_post"], errors="coerce")

    # 3. lignes sans identifiant ou sans date
    df = df.dropna(subset=["id_post", "date_heure_post"])

    # 4. compteurs en entiers (Int64 accepte les valeurs manquantes)
    for col in COLONNES_ENTIERES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # 5. un seul exemplaire par post : l'extraction la plus récente
    df = df.sort_values("date_extraction").drop_duplicates("id_post", keep="last")

    return df


def load_data(df: pd.DataFrame, fichier_sortie: Path) -> dict:
    """Fusionne avec posts_reddit.csv s'il existe, dédoublonne sur id_post, réécrit le fichier.

    Renvoie {forum: nombre de posts NOUVEAUX}.
    Question : quand un id_post existe déjà, quelle ligne gardez-vous ?
    On garde la version de l'extraction la plus récente (compteurs à jour).
    """
    if df.empty:
        return {}
    fichier_sortie.parent.mkdir(parents=True, exist_ok=True)

    if fichier_sortie.exists():
        existant = pd.read_csv(fichier_sortie, dtype={"id_post": str})  # id_post en texte
        existant["date_heure_post"] = pd.to_datetime(existant["date_heure_post"], errors="coerce")
        ids_existants = set(existant["id_post"])
        fusion = pd.concat([existant, df], ignore_index=True)
    else:
        ids_existants = set()
        fusion = df

    # posts nouveaux par forum (0 pour les forums sans nouveauté)
    nouveaux = df[~df["id_post"].isin(ids_existants)]
    par_forum = {forum: 0 for forum in df["forum"].unique()}
    par_forum.update(nouveaux.groupby("forum").size().to_dict())

    # un seul exemplaire par post : le plus récent
    fusion = (fusion.sort_values("date_extraction", kind="stable")
                    .drop_duplicates("id_post", keep="last"))
    fusion.to_csv(fichier_sortie, index=False)

    return par_forum
