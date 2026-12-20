# Class_Video

Application de bureau locale pour lister les vidéos issues de CapTV et repérer leurs doublons potentiels.

## Fonctionnalités

- Analyse d’un dossier, avec prise en charge facultative des sous-dossiers.
- Formats vidéo pris en charge : MP4, MKV, AVI, MOV, WMV, FLV, WebM, M4V, MPG, MPEG, TS, M2TS et OGV.
- Détection des noms identiques après normalisation de la casse, des accents, des séparateurs et de l’extension.
- Ignorance des mentions CapTV `FR`, `EN`, `DE`, `UND`, `PREUMS` et des débits comme `4428k` lors de la comparaison des noms.
- Détection des noms ayant au moins **80 % d’éléments communs** : quatre éléments communs sur cinq donnent un score de 80 %.
- Détection des fichiers ayant exactement la même taille en octets.
- Regroupement des correspondances transitives et affichage de tous les fichiers ou de chaque groupe de doublons.
- Clic sur un fichier pour afficher son nom dans une zone de texte sélectionnable et modifiable, avec copie du nom complet ou de la sélection.

L’application ne supprime et ne renomme aucun fichier. Une taille identique est un indice de doublon, pas une preuve que deux vidéos ont le même contenu.

## Lancer l’application

Python 3.10 ou une version ultérieure est nécessaire, avec le module standard Tkinter.

```bash
python3 -m captv_duplicates
```

Sous Windows, la commande peut être :

```bash
py -m captv_duplicates
```

Sur Ubuntu/Debian, si Tkinter n’est pas installé :

```bash
sudo apt install python3-tk
```

Dans la fenêtre :

1. Cliquez sur **Parcourir…** et choisissez le dossier CapTV.
2. Cochez **Sous-dossiers** si nécessaire, puis cliquez sur **Analyser**.
3. Sélectionnez **Tous les fichiers** ou un groupe de doublons à gauche.
4. Cliquez sur un fichier à droite. Son nom apparaît dans la zone inférieure.
5. Sélectionnez directement une partie du texte, ou utilisez **Tout sélectionner**, **Copier le nom** et **Copier la sélection**.

## Tests et vérifications

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q captv_duplicates tests
```

Le projet n’utilise aucune dépendance Python tierce.
