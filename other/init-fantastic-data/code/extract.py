#!/usr/bin/env python
# coding: utf-8

# """
# Je veux implémenter un ETL en python et postgres.
# Donnes moi la conf docker necessaire.
# 
# Le dockerfile doit créer un volume à partir du dossier principal dont voici l'arborescence :
# 
# Projet
# |- Dockerfile
# |- code
#    |- etl.py
# |- data
#    |- base.db
#    |- departementsInsee2003.txt
#    |- Fantastic
#    |- marketing.csv
# 
# 
# Voici les modules dont a besoin le code python :
# 
# from __future__ import annotations
# import csv
# import logging
# import sys
# from pathlib import Path
# import pandas as pd
# from sqlalchemy import create_engine, text
# from sqlalchemy.engine import URL
# 
# Attention, pour de sraisons de comatibilité entre Postgres et SQLalchemy et psycopg, il me faut ce package précis :
# psycopg2-binary
# 
# 
# Il me faut aussi une base de données Postgres en local dont voici la conf :
# PG_HOST = "localhost"
# PG_PORT = 5432
# PG_DATABASE = "GoldenCollarDB"
# PG_USER = "etudiant1"
# PG_PASSWORD = "9h15DuMatinCEstTropTot"
# """

# In[1]:


#from __future__ import annotations



import csv
import os
import logging
import sys
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# In[2]:


# ============================================================
# 1. PARAMÈTRES MODIFIABLES
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent


# Répertoire des fichiers d'entrée
DATA_DIR = PROJECT_DIR / "data"


# Répertoire des journaux (.log et .bad)
LOG_DIR = PROJECT_DIR / "logs"

# Base SQLite remplaçant la base Oracle
SQLITE_DB = DATA_DIR / "base.db"

# Connexion PostgreSQL : à adapter à ton environnement

PG_HOST = os.getenv("PG_HOST")
PG_PORT = int(os.getenv("PG_PORT"))
PG_DATABASE = os.getenv("PG_DATABASE_F")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv(
    "PG_PASSWORD",
)
PG_SCHEMA = os.getenv("PG_SCHEMA_EXTRACT")



# Encodage et séparateur des fichiers
ENCODING = "utf-8"

# Limites de rejet identiques à Oracle
REJECT_LIMITS = {
    "vente": 1000,
    "departement": 10,
    "marketing": 10,
}

# Fichiers et correspondances de colonnes
FILES = {
    "vente": {
        "filename": "Fantastic",
        "columns": ["ticket", "dateTicket", "ISBN", "magasin"],
        "types": ["str", "str", "str", "str"],
        "separator": ";",
        "has_header" : False,
    },
    
    "departement": {
        "filename": "departementsInsee2003.txt",
        "columns": ["numDepartement", "nomDepartement", "population"],
        "types": ["int", "str", "int"],
        "separator": ";",
        "has_header":False,
    },
    "marketing": {
        "filename": "marketing.csv",
        "columns": [
            "magasin",
            "departement",
            "rayonnage",
            "rayonnageExplicite",
            "rayonBS",
            "rayonRecent",
        ],
        "types": ["str", "str", "str", "str", "str", "str"],
        "separator": ",",
    },
}


# In[3]:


# ============================================================
# 2. JOURNALISATION
# ============================================================

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "extraction_python.log",
            encoding="utf-8",
        ),
        logging.StreamHandler(sys.stdout),
    ],
)

logger = logging.getLogger("extraction")


def file_logger(table_name: str) -> logging.Logger:
    """Crée un journal propre à une table d'extraction."""
    log = logging.getLogger(f"extraction.{table_name}")
    log.setLevel(logging.INFO)
    log.propagate = False

    if not log.handlers:
        handler = logging.FileHandler(
            LOG_DIR / f"{table_name}.txt.log",
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        )
        log.addHandler(handler)

    return log


def write_bad_rows(table_name: str, rejected_rows: list[dict]) -> None:
    """Écrit les lignes rejetées dans un fichier .bad."""
    bad_path = LOG_DIR / f"{table_name}.txt.bad"

    with bad_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["numero_ligne", "motif", "contenu"])

        for row in rejected_rows:
            writer.writerow([
                row["line"],
                row["reason"],
                row["content"],
            ])


# In[4]:


# ============================================================
# 3. CONNEXIONS AUX BASES
# ============================================================

def make_engines():
    """Crée les connexions SQLAlchemy à SQLite et PostgreSQL."""

    sqlite_engine = create_engine(
        URL.create(
            "sqlite",
            database=str(SQLITE_DB),
        )
    )

    pg_engine = create_engine(
        URL.create(
            "postgresql+psycopg2",
            username=PG_USER,
            password=PG_PASSWORD,
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DATABASE,
        ),
        pool_pre_ping=True,
    )

    return sqlite_engine, pg_engine


# In[5]:


# ============================================================
# 4. LECTURE DES FICHIERS EXTERNES
# ============================================================

def convert_value(value: str, kind: str):
    """Convertit une valeur selon le type attendu par la table."""

    value = value.strip()

    # Une chaîne vide devient NULL
    if value == "":
        return None

    if kind == "int":
        # Accepte aussi les entiers représentés par 12.0
        number = float(value.replace(",", "."))
        if not number.is_integer():
            raise ValueError(f"Entier attendu, valeur reçue : {value}")
        return int(number)

    return value


def read_external_file(table_name: str) -> pd.DataFrame:
    """
    Lit un fichier délimité par des points-virgules.
    La première ligne est toujours considérée comme un en-tête.
    Les lignes mal formées ou non convertibles sont journalisées.
    """

    config = FILES[table_name]
    path = DATA_DIR / config["filename"]
    columns = config["columns"]
    types = config["types"]
    has_header = config.get("has_header", True)
    log = file_logger(table_name)

    if not path.is_file():
        log.error("Fichier absent : %s", path)
        raise FileNotFoundError(f"Fichier absent : {path}")

    accepted = []
    rejected = []
    total_data_rows = 0

    # newline="" permet au module csv de gérer correctement
    # les fins de ligne et les champs entre guillemets.
    with path.open(
        "r",
        encoding=ENCODING,
        newline="",
    ) as f:
        reader = csv.reader(
            f,
            delimiter=config["separator"],
            quotechar='"',
            strict=True,
        )

        try:
            if has_header:
                header = next(reader)
        except StopIteration:
            raise ValueError(f"Fichier vide : {path}")

        # Vérification de la structure du fichier.
        if has_header:
            normalized_header = [c.strip().lstrip("\ufeff") for c in header]
            expected_header = columns

            if len(normalized_header) != len(expected_header):
                log.warning(
                    "Nombre de colonnes de l'en-tête inattendu : %s",
                    normalized_header,
            )

        # La première ligne est ignorée comme dans un fichier CSV
        # avec en-tête. On n'impose pas les noms de l'en-tête,
        # car ceux-ci peuvent différer de ceux des tables Oracle.
        log.info("Fichier : %s", path)
        if has_header:
            log.info("En-tête : %s", normalized_header)

        while True:
            try:
                row = next(reader)
            except StopIteration:
                break
            except csv.Error as exc:
                line_number = reader.line_num
                total_data_rows += 1
                rejected.append({
                    "line": line_number,
                    "reason": f"Erreur CSV : {exc}",
                    "content": "",
                })
                continue

            line_number = reader.line_num
            total_data_rows += 1

            if len(row) != len(columns):
                rejected.append({
                    "line": line_number,
                    "reason": (
                        f"{len(columns)} colonnes attendues, "
                        f"{len(row)} reçues"
                    ),
                    "content": SEPARATOR.join(row),
                })
                continue

            try:
                converted = [
                    convert_value(value, kind)
                    for value, kind in zip(row, types)
                ]
            except (ValueError, OverflowError) as exc:
                rejected.append({
                    "line": line_number,
                    "reason": str(exc),
                    "content": SEPARATOR.join(row),
                })
                continue

            accepted.append(converted)
            
            


    # Reproduit le principe du fichier Oracle BADFILE.
    write_bad_rows(table_name, rejected)

    limit = REJECT_LIMITS[table_name]
    log.info("Lignes de données lues : %d", total_data_rows)
    log.info("Lignes acceptées : %d", len(accepted))
    log.info("Lignes rejetées : %d", len(rejected))
    log.info("Limite de rejet : %d", limit)

    if len(rejected) > limit:
        log.error(
            "Limite de rejet dépassée : %d > %d",
            len(rejected),
            limit,
        )
        raise RuntimeError(
            f"{table_name} : limite de rejet dépassée "
            f"({len(rejected)} > {limit})."
        )

    df = pd.DataFrame(accepted, columns=columns)

    # Les valeurs entières nulles restent compatibles avec
    # PostgreSQL : les colonnes seront déclarées nullable.
    log.info("DataFrame préparé : %d lignes", len(df))

    return df


# In[6]:


# ============================================================
# 5. DDL POSTGRESQL
# ============================================================

DDL = [
    # Suppression de la vue et des tables existantes.
    # CASCADE évite les erreurs dues aux dépendances.
    f'DROP VIEW IF EXISTS "{PG_SCHEMA}".catalogue_view CASCADE',
    f'DROP TABLE IF EXISTS "{PG_SCHEMA}".vente CASCADE',
    f'DROP TABLE IF EXISTS "{PG_SCHEMA}".catalogue CASCADE',
    f'DROP TABLE IF EXISTS "{PG_SCHEMA}".departement CASCADE',
    f'DROP TABLE IF EXISTS "{PG_SCHEMA}".marketing CASCADE',

    # Équivalent PostgreSQL des colonnes Oracle.
    f"""
    CREATE TABLE "{PG_SCHEMA}".vente (
        ticket VARCHAR(20),
        "dateTicket" VARCHAR(20),
        "ISBN" VARCHAR(20),
        magasin VARCHAR(20)
    )
    """,

    f"""
    CREATE TABLE "{PG_SCHEMA}".departement (
        "numDepartement" NUMERIC(3),
        "nomDepartement" VARCHAR(30),
        population NUMERIC(10)
    )
    """,

    f"""
    CREATE TABLE "{PG_SCHEMA}".marketing (
        magasin VARCHAR(10),
        departement VARCHAR(10),
        rayonnage CHAR(1),
        "rayonnageExplicite" VARCHAR(30),
        "rayonBS" VARCHAR(2),
        "rayonRecent" VARCHAR(2)
    )
    """,
]


def create_target_objects(pg_engine) -> None:
    """Crée le schéma et les tables d'extraction."""

    with pg_engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{PG_SCHEMA}"'))

        for statement in DDL:
            conn.execute(text(statement))

    logger.info("Schéma et tables PostgreSQL créés.")



# In[7]:


# ============================================================
# 6. EXTRACTION DEPUIS SQLITE
# ============================================================

def read_catalogue(sqlite_engine) -> pd.DataFrame:
    """
    Remplace nf26.catalogue par la table SQLite catalogue.

    Correspondance Oracle -> SQLite :
      isbn        -> isbn
      auteur      -> authors
      titre       -> title
      langue      -> language
      publication -> pubdate
    """

    query = text("""
        SELECT
            isbn,
            authors AS auteur,
            title AS titre,
            language AS langue,
            pubdate AS publication
        FROM catalogue
    """)

    with sqlite_engine.connect() as conn:
        df = pd.read_sql_query(query, conn)

    logger.info("Catalogue SQLite : %d lignes extraites", len(df))
    return df


# In[8]:


# ============================================================
# 7. CHARGEMENT POSTGRESQL
# ============================================================

def load_dataframe(
    pg_engine,
    table_name: str,
    df: pd.DataFrame,
) -> None:
    """Insère les lignes préparées dans une table PostgreSQL."""

    df.to_sql(
        name=table_name,
        con=pg_engine,
        schema=PG_SCHEMA,
        if_exists="append",
        index=False,
        chunksize=1000,
        method="multi",
    )

    logger.info(
        "Chargement PostgreSQL terminé : %s (%d lignes)",
        table_name,
        len(df),
    )


def create_catalogue_view(pg_engine, catalogue_df: pd.DataFrame) -> None:
    """
    Reproduit la vue Oracle avec les colonnes :
    isbn, auteur, titre, langue, publication.
    """

    with pg_engine.begin() as conn:
        conn.execute(text(
            f'DROP VIEW IF EXISTS "{PG_SCHEMA}".catalogue_view CASCADE'
        ))

        conn.execute(text(f"""
            CREATE TABLE "{PG_SCHEMA}".catalogue (
                isbn TEXT,
                auteur TEXT,
                titre TEXT,
                langue TEXT,
                publication TEXT
            )
        """))

    try:
        catalogue_df.to_sql(
            name="catalogue",
            con=pg_engine,
            schema=PG_SCHEMA,
            if_exists="append",
            index=False,
            chunksize=1000,
            method="multi",
        )

        with pg_engine.begin() as conn:
            conn.execute(text(f"""
                CREATE VIEW "{PG_SCHEMA}".catalogue_view
                    (isbn, auteur, titre, langue, publication)
                AS
                SELECT isbn, auteur, titre, langue, publication
                FROM "{PG_SCHEMA}".catalogue
            """))

        logger.info("Vue catalogue_view créée.")

    except Exception:
        logger.exception("Échec de création de la vue catalogue_view.")
        raise


# In[9]:


# ============================================================
# 8. CONTRÔLES ET EXÉCUTION PRINCIPALE
# ============================================================

def check_postgresql(pg_engine) -> None:
    """Vérifie la connexion et l'accès au schéma cible."""

    with pg_engine.connect() as conn:
        version = conn.execute(
            text("SELECT version()")
        ).scalar_one()

    logger.info("Connexion PostgreSQL OK : %s", version)


def main() -> None:
    logger.info("========== DÉBUT DE L'EXTRACTION ==========")

    sqlite_engine = None
    pg_engine = None

    try:
        if not SQLITE_DB.is_file():
            raise FileNotFoundError(
                f"Base SQLite introuvable : {SQLITE_DB}"
            )

        sqlite_engine, pg_engine = make_engines()
        check_postgresql(pg_engine)

        # 1. Lecture et validation des fichiers.
        dataframes = {
            table_name: read_external_file(table_name)
            for table_name in FILES
        }

        # 2. Lecture du catalogue SQLite.
        catalogue_df = read_catalogue(sqlite_engine)

        # 3. Création du schéma et des tables.
        create_target_objects(pg_engine)

        # 4. Chargement des tables externes.
        for table_name, df in dataframes.items():
            load_dataframe(pg_engine, table_name, df)

        # 5. Reproduction de la vue catalogue.
        create_catalogue_view(pg_engine, catalogue_df)

        # 6. Comptage final.
        with pg_engine.connect() as conn:
            for table_name in FILES:
                count = conn.execute(text(
                    f'SELECT COUNT(*) FROM "{PG_SCHEMA}"."{table_name}"'
                )).scalar_one()
                logger.info("%s : %d lignes en base", table_name, count)

            count_catalogue = conn.execute(text(
                f'SELECT COUNT(*) FROM "{PG_SCHEMA}".catalogue'
            )).scalar_one()
            logger.info(
                "Catalogue source : %d lignes en base",
                count_catalogue,
            )

        logger.info("========== EXTRACTION TERMINÉE ==========")

    except Exception:
        logger.exception("ÉCHEC DE L'EXTRACTION")
        raise

    finally:
        if sqlite_engine is not None:
            sqlite_engine.dispose()
        if pg_engine is not None:
            pg_engine.dispose()




# In[ ]:





# In[ ]:





# In[ ]:





# In[10]:


main()


# In[ ]:





# In[ ]:




