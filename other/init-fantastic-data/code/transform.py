
# transformation.py

import os
import sys
import logging

from pathlib import Path

import pandas as pd

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL



# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent

LOG_DIR = PROJECT_DIR / "logs"


# Vérification des identifiants de schéma.
# Ils sont interpolés dans les requêtes SQL et doivent
# donc être des identifiants PostgreSQL valides.

import re

LOG_DIR.mkdir(parents=True, exist_ok=True)



PG_HOST = os.getenv("PG_HOST")
PG_PORT = int(os.getenv("PG_PORT"))
PG_DATABASE = os.getenv("PG_DATABASE_F")
PG_USER = os.getenv("PG_USER")

PG_PASSWORD = os.getenv(
    "PG_PASSWORD"
)

# Schéma contenant les données extraites.
PG_SCHEMA_EXTRACT = os.getenv(
    "PG_SCHEMA_EXTRACT"
)

# Schéma contenant les données transformées.
PG_SCHEMA_TRANSFORM = os.getenv(
    "PG_SCHEMA_TRANSFORM"
)

for schema in [PG_SCHEMA_EXTRACT, PG_SCHEMA_TRANSFORM]:
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", schema):
        raise ValueError(f"Nom de schéma invalide : {schema}")





# ============================================================
# 2. JOURNALISATION
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "transformation_python.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("transformation")


def file_logger(table_name):
    """Crée un journal propre à une table transformée."""

    log = logging.getLogger(f"transformation.{table_name}")

    log.setLevel(logging.INFO)
    log.propagate = False

    if not log.handlers:

        handler = logging.FileHandler(
            LOG_DIR / f"{table_name}.log",
            encoding="utf-8"
        )

        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(message)s"
            )
        )

        log.addHandler(handler)

    return log


# ============================================================
# 3. CONNEXION POSTGRESQL
# ============================================================

url = URL.create(
    drivername="postgresql+psycopg2",
    username=PG_USER,
    password=PG_PASSWORD,
    host=PG_HOST,
    port=PG_PORT,
    database=PG_DATABASE
)

engine = create_engine(
    url,
    pool_pre_ping=True
)


# ============================================================
# 3.5 FONCTIONS
# ============================================================


def charger_catalogue(engine, schema_extract):
    """
    Charge le catalogue depuis PostgreSQL et renvoie
    le DataFrame correspondant à la table objet Oracle.
    """

    sql = f'SELECT * FROM "{schema_extract}".catalogue'

    df = pd.read_sql(sql, engine)

    colonnes = [
        "isbn",
        "auteur",
        "titre",
        "langue",
        "publication"
    ]

    df = df[colonnes].copy()

    return df



def charger_dates(engine, schema_extract):
    """
    Charge les dates des ventes et renvoie
    les dates distinctes.
    """

    sql = f'''
        SELECT DISTINCT "dateTicket"
        FROM "{schema_extract}".vente
        WHERE "dateTicket" IS NOT NULL
    '''

    df = pd.read_sql(sql, engine)

    return df


def charger_ventes(engine, schema_extract):
    """
    Charge les ventes depuis PostgreSQL et renvoie
    les colonnes de la table objet Oracle.
    """

    sql = f'SELECT * FROM "{schema_extract}".vente'

    df = pd.read_sql(sql, engine)

    df = df.rename(
        columns={
            "dateTicket": "fKDateTicket",
            "ISBN": "fKProduit",
            "magasin": "fKMagasin"
        }
    )

    df = df[
        [
            "ticket",
            "fKDateTicket",
            "fKProduit",
            "fKMagasin"
        ]
    ].copy()

    return df

def charger_magasin(engine, schema_extract):
    """
    Charge les départements et le marketing,
    reproduit les vues Oracle et effectue le JOIN.
    """

    sql_departements = (
        f'SELECT * FROM "{schema_extract}".departement'
    )

    sql_marketing = (
        f'SELECT * FROM "{schema_extract}".marketing'
    )

    df_dpt = pd.read_sql(sql_departements, engine)
    df_marketing = pd.read_sql(sql_marketing, engine)

    # Équivalent de f_bdt_vmarketing :
    # suppression du zéro initial du département.

    df_marketing["departement"] = (
        df_marketing["departement"]
        .astype("string")
        .str.replace(r"^0", "", regex=True)
    )

    # Équivalent du JOIN Oracle.

    # Normalisation des clés de jointure.

    df_dpt["_cle_join"] = (
    df_dpt["numDepartement"]
    .astype("int")
    .astype("string")
    .str.strip()
    )

    df_marketing["_cle_join"] = (
    df_marketing["departement"]
    .astype("string")
    .str.strip()
    .str.replace(r"^0", "", regex=True)
    )

    df = pd.merge(
    df_dpt,
    df_marketing,
    on="_cle_join",
    how="right"
    )

    df = df[
        [
            "magasin",
            "numDepartement",
            "nomDepartement",
            "population",
            "rayonnage",
            "rayonnageExplicite",
            "rayonBS",
            "rayonRecent"
        ]
    ].copy()

    df = df.rename(
        columns={
            "numDepartement": "departement"
        }
    )
    
    
    print("29893\n"*100)
    print(df_marketing["_cle_join"])
    print(df_dpt["_cle_join"])
    print(df.head())
    print("29893\n"*100)


    return df



# ============================================================
# 4. CRÉATION DU SCHÉMA TRANSFORM
# ============================================================

def creer_schema():

    with engine.begin() as conn:

        conn.execute(
            text(
                f'CREATE SCHEMA IF NOT EXISTS "{PG_SCHEMA_TRANSFORM}"'
            )
        )

    logger.info(
        f"Schéma {PG_SCHEMA_TRANSFORM} vérifié."
    )


# ============================================================
# 5. FONCTIONS DE COMPTAGE
# ============================================================

def compter_lignes(schema, table):

    sql = text(
        f'SELECT COUNT(*) FROM "{schema}"."{table}"'
    )

    with engine.connect() as conn:

        return conn.execute(sql).scalar_one()


def journaliser_comparaison(
    nom_table,
    nombre_extract,
    nombre_transform,
    log
):

    log.info(f"Lignes Extract : {nombre_extract}")
    log.info(f"Lignes Transform : {nombre_transform}")

    if nombre_extract == nombre_transform:

        log.info("Comparaison réussie.")

    else:

        log.warning(
            "Différence de lignes entre Extract et Transform."
        )


# ============================================================
# 6. CRÉATION DES TABLES TRANSFORM
# ============================================================

def creer_tables():

    logger.info("Création des tables Transform.")

    # Les quatre tables sont créées à partir des DataFrames.
    # Les contraintes seront ajoutées après les insertions.

    # Catalogue
    df_catalogue = charger_catalogue(
        engine,
        PG_SCHEMA_EXTRACT
    )

    df_catalogue.to_sql(
        name="catalogue",
        con=engine,
        schema=PG_SCHEMA_TRANSFORM,
        if_exists="replace",
        index=False
    )

    # Magasin
    df_magasin = charger_magasin(
        engine,
        PG_SCHEMA_EXTRACT
    )

    df_magasin.to_sql(
        name="magasin",
        con=engine,
        schema=PG_SCHEMA_TRANSFORM,
        if_exists="replace",
        index=False
    )

    # Date
    df_date = charger_dates(
        engine,
        PG_SCHEMA_EXTRACT
    )

    df_date.to_sql(
        name="date",
        con=engine,
        schema=PG_SCHEMA_TRANSFORM,
        if_exists="replace",
        index=False
    )

    # Vente
    df_vente = charger_ventes(
        engine,
        PG_SCHEMA_EXTRACT
    )

    df_vente.to_sql(
        name="vente",
        con=engine,
        schema=PG_SCHEMA_TRANSFORM,
        if_exists="replace",
        index=False
    )

    logger.info("Création et alimentation des tables terminées.")

    return {
        "catalogue": df_catalogue,
        "magasin": df_magasin,
        "date": df_date,
        "vente": df_vente
    }


# ============================================================
# 7. CONTRAINTES D'INTÉGRITÉ
# ============================================================

def creer_contraintes():

    logger.info("Création des contraintes d'intégrité.")

    schema = PG_SCHEMA_TRANSFORM

    ddl = [

        # Catalogue : clé primaire ISBN.
        f'''
        ALTER TABLE "{schema}".catalogue
        ADD CONSTRAINT pk_bdt_catalogue
        PRIMARY KEY ("isbn")
        ''',

        # Magasin : clé primaire.
        f'''
        ALTER TABLE "{schema}".magasin
        ADD CONSTRAINT pk_bdt_magasin
        PRIMARY KEY (magasin)
        ''',

        # Contraintes NOT NULL du type objet magasin.
        f'''
        ALTER TABLE "{schema}".magasin
        ALTER COLUMN departement SET NOT NULL,
        ALTER COLUMN "nomDepartement" SET NOT NULL,
        ALTER COLUMN population SET NOT NULL,
        ALTER COLUMN rayonnage SET NOT NULL,
        ALTER COLUMN "rayonnageExplicite" SET NOT NULL,
        ALTER COLUMN "rayonBS" SET NOT NULL,
        ALTER COLUMN "rayonRecent" SET NOT NULL
        ''',

        # Vérification des valeurs du rayonnage.
        f'''
        ALTER TABLE "{schema}".magasin
        ADD CONSTRAINT ck_bdt_rayonnage
        CHECK (rayonnage IN ('Y', 'E', 'A'))
        ''',

        f'''
        ALTER TABLE "{schema}".magasin
        ADD CONSTRAINT ck_bdt_rayonnage_explicite
        CHECK ("rayonnageExplicite" IN ('Year', 'Editor', 'Author'))
        ''',

        f'''
        ALTER TABLE "{schema}".magasin
        ADD CONSTRAINT ck_bdt_rayon_bs
        CHECK ("rayonBS" IN ('0', '1'))
        ''',

        f'''
        ALTER TABLE "{schema}".magasin
        ADD CONSTRAINT ck_bdt_rayon_recent
        CHECK ("rayonRecent" IN ('0', '1'))
        ''',

        # Date : clé primaire.
        f'''
        ALTER TABLE "{schema}"."date"
        ADD CONSTRAINT pk_bdt_date
        PRIMARY KEY ("dateTicket")
        ''',

        # Vente : clé étrangère vers Date.
        f'''
        ALTER TABLE "{schema}".vente
        ADD CONSTRAINT fk_bdt_vente_date
        FOREIGN KEY ("fKDateTicket")
        REFERENCES "{schema}"."date" ("dateTicket")
        '''
    ]

    with engine.begin() as conn:

        for commande in ddl:

            conn.execute(text(commande))

    logger.info("Contraintes créées avec succès.")


# ============================================================
# 8. STATISTIQUES ET COMPARAISONS
# ============================================================

def statistiques(dataframes):

    logger.info("**********************************")
    logger.info("STATISTIQUES DE TRANSFORMATION")
    logger.info("**********************************")

    # Catalogue
    log = file_logger("catalogue")

    nb_extract = compter_lignes(
        PG_SCHEMA_EXTRACT,
        "catalogue"
    )

    nb_transform = compter_lignes(
        PG_SCHEMA_TRANSFORM,
        "catalogue"
    )

    journaliser_comparaison(
        "catalogue",
        nb_extract,
        nb_transform,
        log
    )

    # Magasin
    log = file_logger("magasin")

    nb_departements = compter_lignes(
        PG_SCHEMA_EXTRACT,
        "departement"
    )

    nb_marketing = compter_lignes(
        PG_SCHEMA_EXTRACT,
        "marketing"
    )

    nb_transform = compter_lignes(
        PG_SCHEMA_TRANSFORM,
        "magasin"
    )

    log.info(f"Départements Extract : {nb_departements}")
    log.info(f"Marketing Extract : {nb_marketing}")
    log.info(f"Magasins Transform : {nb_transform}")

    log.info(
        "Nombre de lignes du JOIN département / marketing : "
        f"{nb_transform}"
    )

    # Date
    log = file_logger("date")

    nb_vente_extract = compter_lignes(
        PG_SCHEMA_EXTRACT,
        "vente"
    )

    nb_dates_distinctes = dataframes["date"].shape[0]

    nb_dates_transform = compter_lignes(
        PG_SCHEMA_TRANSFORM,
        "date"
    )

    log.info(f"Lignes vente Extract : {nb_vente_extract}")
    log.info(f"Dates distinctes Extract : {nb_dates_distinctes}")
    log.info(f"Dates Transform : {nb_dates_transform}")

    # Vente
    log = file_logger("vente")

    nb_extract = compter_lignes(
        PG_SCHEMA_EXTRACT,
        "vente"
    )

    nb_transform = compter_lignes(
        PG_SCHEMA_TRANSFORM,
        "vente"
    )

    journaliser_comparaison(
        "vente",
        nb_extract,
        nb_transform,
        log
    )


# ============================================================
# 9. ANALYSE DES TABLES
# ============================================================

def analyser_tables():

    logger.info("Analyse des tables Transform.")

    commandes = [

        f'ANALYZE "{PG_SCHEMA_TRANSFORM}".catalogue',

        f'ANALYZE "{PG_SCHEMA_TRANSFORM}".magasin',

        f'ANALYZE "{PG_SCHEMA_TRANSFORM}"."date"',

        f'ANALYZE "{PG_SCHEMA_TRANSFORM}".vente'
    ]

    with engine.begin() as conn:

        for commande in commandes:

            conn.execute(text(commande))

    logger.info("Analyse des tables terminée.")


# ============================================================
# 10. EXÉCUTION PRINCIPALE
# ============================================================

def main():

    logger.info("")
    logger.info("################################## BDT ##################################")

    try:

        logger.info("Début de la transformation.")

        creer_schema()

        dataframes = creer_tables()

        creer_contraintes()

        statistiques(dataframes)

        analyser_tables()

        logger.info("##################################")
        logger.info("TRANSFORMATION TERMINÉE AVEC SUCCÈS")
        logger.info("##################################")

    except Exception:

        logger.exception(
            "Erreur lors de l'exécution de la transformation."
        )

        raise

    finally:

        engine.dispose()


if __name__ == "__main__":

    main()

