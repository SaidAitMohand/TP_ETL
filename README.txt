## Commencer un TP

> NB : toutes les commandes données ici sont à saisir dans un terminal. Pour lancer un terminal :
- Windows : ouvrir PowerShell
- Linux : CTRL + ALT + T
- macOS : ouvrir Terminal
- VSCode : ouvrir le terminal de VSCode dans « Terminal » (menu tout en haut), puis « New Terminal »

> Assurez-vous que « docker » et « docker compose » sont bien installés. Pour tester, les deux commandes suivantes saisies dans un terminal doivent renvoyer un numéro de version :
docker --version
docker compose version

> Sur votre ordinateur, créez un dossier COURS-XXX-TP-XXX (peu importe le nom, du moment que vous le retenez).

> Téléchargez l'ensemble des fichiers du TP fournis par le professeur et placez-les dans COURS-XXX-TP-XXX. Si ce que vous avez téléchargé est un fichier .zip, extrayez-le dans COURS-XXX-TP-XXX.

> IMPORTANT : le dossier COURS-XXX-TP-XXX doit contenir au moins les fichiers docker-compose.yml, Dockerfile et requirements.txt.

> Si vous êtes sous Windows, ouvrez Docker Desktop.

> Ouvrez VSCode.

> Dans VSCode, ouvrez le dossier COURS-XXX-TP-XXX.

> Ouvrez un terminal dans VSCode (Terminal > New Terminal).

> IMPORTANT : vérifiez que votre terminal se trouve bien dans le dossier COURS-XXX-TP-XXX. Pour le vérifier, tapez « ls » dans la console, puis validez. Cette commande affiche la liste de tous les fichiers et dossiers contenus dans le dossier dans lequel se trouve votre terminal (le « répertoire courant »).
- Si « ls » affiche une liste de fichiers dans laquelle figurent les fichiers docker-compose.yml, Dockerfile et requirements.txt, c'est bon.
- Si « ls » n'affiche pas ces fichiers, votre terminal n'est pas dans le bon dossier. Changez de répertoire courant grâce à la commande « cd » (ce qui signifie « change directory »).

> Copiez le contenu de COURS-XXX-TP-XXX/workspace/SUJETS/BAC?-???/TP-S? dans workspace/TP_en_cours (si TP_en_cours contient déjà un ancien TP terminé, déplacez-le dans workspace/Anciens_TPs).

> Repérez le nom du profil en fonction de votre cours :
- BAC+5 Machine Learning : cours-ml
- BAC+4 BI / Big Data : cours-bi
- BAC+5 Flask / API : cours-api
- BAC+5 UML : cours-uml

> Lancez le conteneur correspondant à votre cours, en remplaçant « cours-xxx » par le profil repéré à l'étape précédente :
- La première fois, construisez les images des conteneurs en tapant (une seule exécution nécessaire : ne retapez pas cette commende les jours suivants) :
docker compose --profile cours-xxx build
- Lancez les conteneurs avec :
docker compose --profile cours-xxx up

> Les conteneurs Docker restent actifs tant que le terminal est ouvert. Si vous devez saisir d'autres commandes dans le terminal, ouvrez un deuxième terminal.

> Si vous souhaitez que les conteneurs Docker restent actifs même en fermant le terminal, saisissez ...
docker compose --profile cours-xxx up -d
> ... mais dans ce cas, lorsque vous avez terminé votre TP, pensez à arrêter les conteneurs avec :
docker compose --profile cours-xxx down

--------------------------------------------------------------------------

## Liste des services :
- JupyterLab : http://localhost:8101 (mot de passe : TP)
- Flask : http://localhost:8102 (il faut d'abord lancer Flask, cf. ci-dessous)
- Adminer : http://localhost:8104
- Terminal : http://localhost:8106

Ils sont accessibles via un navigateur web (Chrome, Firefox, Edge, Safari, etc.).

Bases de données :
- MySQL : Hôte = localhost ; port = 8105
- PostgreSQL : Hôte = localhost ; port = 8103
--------------------------------------------------------------------------

## Si vous devez lancer Flask :

> Entrez dans le service « lab-python » du conteneur :
docker compose exec lab-python bash
> (Si vous devez en sortir, tapez CTRL+D)

> Repérez le nom du fichier Python contenant le code de votre application Flask (exemple : mon-app.py). Vous venez normalement de le copier dans workspace/TP_en_cours.

> Lancez le serveur Flask (remplacez « mon-app.py » par le nom de votre fichier Python) :
flask --app TP_en_cours/mon-app.py run --host 0.0.0.0 --port 8102 --debug

> Si le message « Error » apparaît, c'est qu'il y a une erreur (#CaptainObvious).
> Si le message « Running on http://127.0.0.1:8102 » apparaît, c'est que le serveur Flask est lancé.
> Il reste lancé jusqu'à la fermeture du terminal ou jusqu'à l'exécution de la commande CTRL+C.

> Tant que le serveur est lancé, vous pouvez ouvrir un navigateur web (Chrome, Firefox, Edge, Opera, etc.) et saisir dans la barre d'adresse :
localhost:8102
> ou bien (c'est la même chose) :
127.0.0.1:8102

