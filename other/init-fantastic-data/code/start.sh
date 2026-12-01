
#!/bin/sh

set -e

echo "Vérification de la base PostgreSQL..."

until pg_isready -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DATABASE_F"; do
    sleep 2
done



############################################
echo "Vérification de l'existence de la base $PG_DATABASE_F..."

DB_EXISTS=$(
python -c "
import os
import psycopg2

conn = psycopg2.connect(
    host=os.environ['PG_HOST'],
    port=os.environ['PG_PORT'],
    dbname='postgres',
    user=os.environ['PG_USER'],
    password=os.environ['PG_PASSWORD']
)

conn.autocommit = True
cur = conn.cursor()

cur.execute(
    'SELECT EXISTS (SELECT 1 FROM pg_database WHERE datname = %s)',
    (os.environ['PG_DATABASE_F'],)
)

exists = cur.fetchone()[0]

if not exists:
    db_name = os.environ['PG_DATABASE_F']
    print('False')
    cur.execute('CREATE DATABASE \"' + db_name.replace('\"', '\"\"') + '\"')
else:
    print('True')

cur.close()
conn.close()
"
)

if [ "$DB_EXISTS" = "False" ]; then
    echo "Base $PG_DATABASE_F créée."
else
    echo "La base $PG_DATABASE_F existe déjà."
fi

##############################################

echo "Vérification des données transformées..."

RESULT=$(
python -c "
import os
import psycopg2

conn = psycopg2.connect(
    host=os.environ['PG_HOST'],
    port=os.environ['PG_PORT'],
    dbname=os.environ['PG_DATABASE_F'],
    user=os.environ['PG_USER'],
    password=os.environ['PG_PASSWORD']
)

cur = conn.cursor()

cur.execute('''
    SELECT
        EXISTS (
            SELECT 1
            FROM information_schema.schemata
            WHERE schema_name = %s
        )
''', (
    os.environ['PG_SCHEMA_TRANSFORM'],
))


exists = cur.fetchone()[0]

if exists:
    cur.execute(
        'SELECT COUNT(*) FROM transformation.catalogue'
    )
    count = cur.fetchone()[0]
    print(count)
else:
    print(0)

cur.close()
conn.close()
"
)

if [ "$RESULT" = "0" ]; then
    echo "Lancement de l'extraction..."
    python code/extract.py

    echo "Lancement de la transformation..."
    python code/transform.py
else
    echo "Les données transformées existent déjà."
fi


