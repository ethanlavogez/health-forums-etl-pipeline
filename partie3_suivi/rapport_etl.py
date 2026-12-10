"""Rapport d'exécution HTML d'un run de l'ETL.

Usage :
    python rapport_etl.py --date-extraction 2026-01-10
    python rapport_etl.py --id-execution "20261210-154912-983"
"""
import argparse
from pathlib import Path

import pandas as pd


def choisir_execution(chargement: pd.DataFrame, id_execution=None, date_extraction=None) -> pd.Series:
    """La ligne de chargement.csv demandée : par identifiant, sinon la dernière pour cette date."""
    if id_execution:
        sel = chargement[chargement["id_execution"] == id_execution]
    else:
        sel = chargement[chargement["date_extraction"] == date_extraction]
    if sel.empty:
        raise SystemExit(f"Aucune exécution trouvée ({id_execution or date_extraction})")
    return sel.iloc[-1]  # la plus récente


def compter_niveaux(log_path: Path, id_execution: str) -> dict:
    """Nombre de lignes [WARN] et [ERROR] écrites par CETTE exécution."""
    compte = {"WARN": 0, "ERROR": 0}
    if not log_path.exists():
        return compte
    dans_bloc = False
    for ligne in log_path.read_text(encoding="utf-8").splitlines():
        if "Début de l'ETL" in ligne:
            dans_bloc = f"(exécution {id_execution})" in ligne  # ouvre ou ferme le bloc
            continue
        if dans_bloc:
            for niveau in compte:
                if f"[{niveau}]" in ligne:
                    compte[niveau] += 1
    return compte


def indicateurs(run: pd.Series, historique: pd.DataFrame, path_input: Path,
                path_output: Path, log_path: Path) -> pd.DataFrame:
    """Tableau (Indicateur, Valeur)."""
    hist = historique[historique["id_execution"] == run["id_execution"]]
    sans_nouveau = hist.loc[hist["nb_lignes_chargees"] == 0, "forum"].tolist()

    sortie = path_output / "posts_reddit.csv"
    total = len(pd.read_csv(sortie, dtype={"id_post": str})) if sortie.exists() else 0

    dossier = path_input / run["date_extraction"]
    nb_fichiers = len(list(dossier.glob("*.csv"))) if dossier.exists() else 0

    niveaux = compter_niveaux(log_path, run["id_execution"])

    lignes = [
        ("Statut", run["statut"]),
        ("Durée (secondes)", run["duree_secondes"]),
        ("Fichiers dans la source", nb_fichiers),
        ("Forums traités", len(hist)),
        ("Lignes lues", run["nb_lignes_lues"]),
        ("Lignes après transformation", run["nb_lignes_transformees"]),
        ("Lignes chargées (nouvelles)", run["nb_lignes_chargees"]),
        ("Total cumulé de posts", total),
        ("Nombre de WARN", niveaux["WARN"]),
        ("Nombre de ERROR", niveaux["ERROR"]),
        ("Forums sans nouvelle ligne", ", ".join(sans_nouveau) or "aucun"),
    ]
    return pd.DataFrame(lignes, columns=["Indicateur", "Valeur"])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--id-execution")
    g.add_argument("--date-extraction")
    p.add_argument("--path-input", default="../data")
    p.add_argument("--path-output", default="../partie1-2_etl/output")
    p.add_argument("--log-path", default="../partie1-2_etl/log/etl.log")
    a = p.parse_args()

    out = Path(a.path_output)
    chargement = pd.read_csv(out / "chargement.csv", dtype=str)
    historique = pd.read_csv(out / "historique_chargement.csv", dtype={"id_execution": str})
    run = choisir_execution(chargement, a.id_execution, a.date_extraction)
    table = indicateurs(run, historique, Path(a.path_input), out, Path(a.log_path))

    date = run["date_extraction"]
    couleur = "green" if run["statut"] == "succès" else "red"
    erreur = (f"<p><b>Message d'erreur :</b> {run['message_erreur']}</p>"
              if pd.notna(run["message_erreur"]) and run["message_erreur"] else "")
    executions_date = chargement[chargement["date_extraction"] == date]

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Rapport ETL {date}</title>
<style>
  body {{ font-family: sans-serif; margin: 2em; }}
  table {{ border-collapse: collapse; margin-bottom: 2em; }}
  th, td {{ border: 1px solid #ccc; padding: 4px 10px; text-align: left; }}
  th {{ background: #f0f0f0; }}
</style>
</head>
<body>
<h1>Rapport d'exécution de l'ETL – {date}</h1>
<p>Exécution : {run['id_execution']}<br>
Statut : <b style="color:{couleur}">{run['statut']}</b></p>
{erreur}
<h2>Indicateurs</h2>
{table.to_html(index=False)}
<h2>Toutes les exécutions pour le {date}</h2>
{executions_date.to_html(index=False, na_rep="")}
</body>
</html>"""

    fichier = Path(f"rapport_{date}.html")
    fichier.write_text(html, encoding="utf-8")
    print(f"Rapport écrit : {fichier.resolve()}")


if __name__ == "__main__":
    main()
