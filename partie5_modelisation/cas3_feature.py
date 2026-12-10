"""Partie 5, cas 3 : calculer une feature. À lancer depuis partie5_modelisation/ : python cas3_feature.py

Pour chaque séjour, rehospit_30j vaut 1 si le même patient est réadmis dans les 30 jours
qui suivent la sortie, 0 sinon. Une valeur par séjour.
Piste : trier par patient et date d'admission, puis regarder l'admission suivante du même patient
(groupby + shift en pandas, LEAD en SQL).
"""
import pandas as pd


def rehospit_30j(sejours: pd.DataFrame) -> pd.DataFrame:
    """Renvoie les séjours avec une colonne rehospit_30j (0 ou 1)."""
    df = sejours.sort_values(["id_patient", "date_admission"]).copy()

    # admission suivante du même patient (NaT si c'est son dernier séjour)
    prochaine = df.groupby("id_patient")["date_admission"].shift(-1)

    # délai entre la sortie et la réadmission suivante
    delai = (prochaine - df["date_sortie"]).dt.days

    # 1 si réadmis dans les 30 jours qui suivent la sortie, sinon 0
    df["rehospit_30j"] = ((delai >= 0) & (delai <= 30)).astype(int)
    return df


if __name__ == "__main__":
    sejours = pd.read_csv("data/sejours.csv", parse_dates=["date_admission", "date_sortie"], dayfirst=True)
    resultat = rehospit_30j(sejours)
    if resultat is None:
        raise SystemExit("[À FAIRE] rehospit_30j() ne renvoie rien : complétez-la.")
    print(resultat.to_string(index=False))
    assert len(resultat) == len(sejours), "Il faut exactement une ligne par séjour"
    assert set(resultat["rehospit_30j"].unique()) <= {0, 1}, "rehospit_30j vaut 0 ou 1"
