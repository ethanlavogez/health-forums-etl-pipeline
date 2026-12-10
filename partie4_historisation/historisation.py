"""Historisation des posts en SCD type 2.

Chaque version d'un post porte : version, date_debut_validite,
date_fin_validite (vide = version en cours) et is_current.
"""
from pathlib import Path

import pandas as pd

COLONNES_METIER = ["titre", "auteur", "texte", "categorie",
                   "nb_commentaires", "nb_reactions", "date_heure_post"]
COLONNES_VERSION = ["version", "date_debut_validite", "date_fin_validite", "is_current"]


def has_changed(nouveau: pd.Series, ancien: pd.Series) -> bool:
    """Vrai si au moins une colonne métier diffère (deux valeurs manquantes sont égales)."""
    for col in COLONNES_METIER:
        a, b = nouveau.get(col), ancien.get(col)
        if pd.isna(a) and pd.isna(b):
            continue  # deux manquantes = égales
        if pd.isna(a) or pd.isna(b) or a != b:
            return True
    return False


def create_new_version(post: pd.Series, version: int, date_extraction: str) -> dict:
    ligne = {"id_post": post["id_post"]}
    ligne.update({col: post.get(col) for col in COLONNES_METIER})
    ligne.update({"version": version, "date_debut_validite": date_extraction,
                  "date_fin_validite": None, "is_current": True})
    return ligne


def close_version(historique: pd.DataFrame, index, date_fin: str) -> None:
    """Ferme une version : elle cesse d'être valide à date_fin."""
    historique.loc[index, "date_fin_validite"] = date_fin
    historique.loc[index, "is_current"] = False


def get_current_version(historique: pd.DataFrame, id_post: str):
    """Renvoie (index, ligne) de la version en cours, ou (None, None)."""
    sel = historique[(historique["id_post"] == id_post) & (historique["is_current"] == True)]
    if sel.empty:
        return None, None
    return sel.index[0], sel.iloc[0]


def historiser_batch(nouveaux: pd.DataFrame, historique: pd.DataFrame, date_extraction: str) -> pd.DataFrame:
    """Intègre une extraction :
    - post inconnu           -> version 1
    - post inchangé          -> rien
    - post modifié           -> fermer la version courante, créer la suivante
    Un post absent n'est PAS fermé : il peut réapparaître."""
    historique = historique.copy()
    a_ajouter = []

    for _, post in nouveaux.iterrows():
        index, courant = get_current_version(historique, post["id_post"])
        if courant is None:
            a_ajouter.append(create_new_version(post, 1, date_extraction))
        elif has_changed(post, courant):
            close_version(historique, index, date_extraction)
            a_ajouter.append(create_new_version(post, int(courant["version"]) + 1, date_extraction))
        # inchangé : rien

    if a_ajouter:
        ajout = pd.DataFrame(a_ajouter)
        historique = ajout if historique.empty else pd.concat([historique, ajout], ignore_index=True)
    return historique


def etat_a_date(historique: pd.DataFrame, date: str) -> pd.DataFrame:
    """Photographie de la table telle qu'elle était à une date donnée."""
    debut_ok = historique["date_debut_validite"] <= date
    fin_ok = historique["date_fin_validite"].fillna("9999-12-31") > date  # vide = toujours valide
    return historique[debut_ok & fin_ok]


if __name__ == "__main__":
    hist = pd.DataFrame(columns=["id_post", *COLONNES_METIER, *COLONNES_VERSION])
    for dossier in sorted(Path("data_test").iterdir()):
        for fichier in dossier.glob("*.csv"):
            hist = historiser_batch(pd.read_csv(fichier, dtype={"id_post": str}), hist, dossier.name)
            if hist is None:
                raise SystemExit("[À FAIRE] historiser_batch() ne renvoie rien : complétez-la "
                                 "(elle doit renvoyer l'historique mis à jour).")
    hist["is_current"] = hist["is_current"].astype(bool)
    Path("output").mkdir(exist_ok=True)
    hist.to_csv("output/posts_historises.csv", index=False)

    # Contrôles attendus (voir le sujet) :
    #   10 versions au total, 5 versions en cours,
    #   post_3 version 2 valide du 2020-01-02 au 2020-01-03, post_4 : 1 seule version
    print(hist.groupby("id_post")["version"].max())
    print(f"{len(hist)} versions au total, {hist['is_current'].sum()} en cours")
    print(hist.loc[hist["id_post"] == "post_3", ["version", "nb_reactions",
                                                  "date_debut_validite", "date_fin_validite"]])

    photo = etat_a_date(hist, "2020-01-02")
    reactions = photo.loc[photo["id_post"] == "post_3", "nb_reactions"].iloc[0]
    print(f"Réactions de post_3 le 2020-01-02 : {reactions}")
