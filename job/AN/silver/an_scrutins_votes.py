# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/silver/an_scrutins_votes.ipynb

# %%
import pandas as pd
import zipfile
import json
import logging
import sys

# Configuration des chemins
from popolitics_lib.config import AN_BRONZE
from popolitics_lib.config import AN_SILVER

# %%
# Configuration du logger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
# Configuration du logger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%

# Chemin vers le fichier ZIP dans Bronze
zip_file = AN_BRONZE / "scrutins.json.zip"

# Ouvrir le ZIP et récupérer la liste des fichiers
with zipfile.ZipFile(zip_file, "r") as zip_ref:
    print(len(zip_ref.namelist()), "fichiers dans le ZIP")

# %%
zip_ref.namelist()[:5]

# %%
scrutins = []
votes_individuels = []

# %%

logging.info("Traitement du fichier des scrutins et votes : %s", zip_file)

scrutins = []
votes_individuels = []

try:
    logging.info("Début du traitement du fichier des scrutins et votes")

    # ============================================================
    # 1. OUVERTURE DU ZIP
    # ============================================================

    with zipfile.ZipFile(zip_file, "r") as zip_ref:

        # ============================================================
        # 2. PARCOURS DES FICHIERS JSON
        # ============================================================

        for fichier in zip_ref.namelist():

            if not fichier.endswith(".json"):
                continue

            with zip_ref.open(fichier) as f:
                data = json.load(f)

            scrutin = data["scrutin"]

            uid_scrutin = scrutin["uid"]

            # ============================================================
            # 3. TABLE SCRUTINS
            # ============================================================

            synthese = scrutin.get("syntheseVote", {})
            decompte = synthese.get("decompte", {})

            scrutins.append({
                "uid": uid_scrutin,
                "numero": scrutin.get("numero"),
                "legislature": scrutin.get("legislature"),
                "date_scrutin": scrutin.get("dateScrutin"),
                "type_vote": scrutin.get("typeVote", {}).get("libelleTypeVote"),
                "sort": scrutin.get("sort", {}).get("code"),
                "titre": scrutin.get("titre"),

                "nombre_votants": synthese.get("nombreVotants"),
                "suffrages_exprimes": synthese.get("suffragesExprimes"),

                "pour": decompte.get("pour"),
                "contre": decompte.get("contre"),
                "abstentions": decompte.get("abstentions"),
                "non_votants": decompte.get("nonVotants")
            })

            # ============================================================
            # 4. TABLE VOTES INDIVIDUELS
            # ============================================================

            ventilation = scrutin.get("ventilationVotes", {})
            organe = ventilation.get("organe", {})
            groupes = organe.get("groupes", {}).get("groupe", [])

            # Un seul groupe peut être représenté par un dict
            if isinstance(groupes, dict):
                groupes = [groupes]

            for groupe in groupes:

                organe_groupe = groupe.get("organeRef")

                vote = groupe.get("vote", {})
                nominatif = vote.get("decompteNominatif", {})

                positions = {
                    "pour": nominatif.get("pours"),
                    "contre": nominatif.get("contres"),
                    "abstention": nominatif.get("abstentions"),
                    "non_votant": nominatif.get("nonVotants")
                }

                for position, bloc in positions.items():

                    if bloc is None:
                        continue

                    votants = bloc.get("votant")

                    if votants is None:
                        continue

                    # Un seul votant peut être représenté par un dict
                    if isinstance(votants, dict):
                        votants = [votants]

                    for votant in votants:

                        votes_individuels.append({
                            "uid_scrutin": uid_scrutin,
                            "organe_groupe": organe_groupe,
                            "acteur_ref": votant.get("acteurRef"),
                            "mandat_ref": votant.get("mandatRef"),
                            "position": position,
                            "par_delegation": votant.get("parDelegation"),
                            "num_place": votant.get("numPlace"),
                            "cause_position_vote": votant.get("causePositionVote")
                        })

    logging.info(
        "Traitement terminé : %s scrutins et %s votes individuels",
        len(scrutins),
        len(votes_individuels)
    )

except Exception as e:

    logging.exception(
        "ÉCHEC DU TRAITEMENT : impossible de traiter le fichier des scrutins et votes."
    )

    raise RuntimeError(
        "Échec du traitement du fichier des scrutins et votes"
    ) from e

logging.info("Traitement du fichier des scrutins et votes terminé avec succès")

# %%
logging.info(f"Création des DataFrames à partir des listes de scrutins et votes individuels")

try:
    logging.info(f"Début de la création des DataFrames à partir des listes de scrutins et votes individuels")

    df_scrutins = pd.DataFrame(scrutins)
    
    df_votes_individuels = pd.DataFrame(votes_individuels)

except Exception as e:
    logging.exception(
        f"ÉCHEC DE LA CRÉATION DES DATAFRAMES : impossible de créer les DataFrames à partir des listes de scrutins et votes individuels. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec de la création des DataFrames") from e

logging.info(f"Fin de la création des DataFrames à partir des listes de scrutins et votes individuels")

# %%
logging.info(f"Enregistrement des DataFrames dans des fichiers Parquet")

try:
    logging.info(f"Début de l'enregistrement des DataFrames dans des fichiers Parquet")

    output_file_scrutins = AN_SILVER / "scrutins.parquet"
    output_file_scrutins.parent.mkdir(parents=True, exist_ok=True)

    df_scrutins.to_parquet(output_file_scrutins, index=False)

    print(f"Fichier enregistré : {output_file_scrutins}")

except Exception as e:
    logging.exception(
        f"ÉCHEC DE L'ENREGISTREMENT DES DATAFRAMES : impossible d'enregistrer les DataFrames dans des fichiers Parquet. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec de l'enregistrement des DataFrames") from e   

# %%
logging.info(f"Fin de l'enregistrement des DataFrames dans des fichiers Parquet")

try:
    logging.info(f"Début de l'enregistrement des DataFrames dans des fichiers Parquet")

    output_file_votes_individuels = AN_SILVER / "votes_individuels.parquet"
    output_file_votes_individuels.parent.mkdir(parents=True, exist_ok=True)

    df_votes_individuels.to_parquet(output_file_votes_individuels, index=False)

    print(f"Fichier enregistré : {output_file_votes_individuels}")
    
except Exception as e:
    logging.exception(
        f"ÉCHEC DE L'ENREGISTREMENT DES DATAFRAMES : impossible d'enregistrer les DataFrames dans des fichiers Parquet. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec de l'enregistrement des DataFrames") from e

# %%

