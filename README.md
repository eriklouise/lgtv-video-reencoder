# lgtv-video-reencoder

Outil en ligne de commande (Linux : Fedora, RHEL, etc.) qui :
1. scanne un répertoire et ses sous-répertoires à la recherche de vidéos probablement illisibles sur un téléviseur LG 64SM8600PLA (webOS 5.40.20) ;
2. écrit leur chemin complet dans un fichier texte ;
3. optionnellement, les réencode en HEVC (x265) / MKV.

## Prérequis
- Python 3.8+ (bibliothèque standard uniquement)
- `ffmpeg` et `ffprobe` (avec `libx265`)

Fedora : `sudo dnf install ffmpeg-free` (ou `ffmpeg` via RPM Fusion). Vérifier la présence de x265 avec `ffmpeg -encoders | grep x265`.

## Utilisation
```
# Listing seul
python3 lgtv_scan.py /chemin/videos -o incompatibles.txt [-r raisons.tsv] [-j 4]

# Listing + réencodage
python3 lgtv_scan.py /chemin/videos --reencode [--outdir out_folder] [--crf 18] [--preset slow] [--overwrite]
```

| Option | Rôle |
|---|---|
| `-o` | fichier de sortie : un chemin absolu par ligne (défaut `incompatibles.txt`) |
| `-r` | fichier optionnel chemin + raisons (séparés par tabulation) |
| `-j` | nombre d'analyses `ffprobe` parallèles |
| `--reencode` | réencode les vidéos incompatibles |
| `--outdir` | dossier de sortie (défaut : à côté de la source) |
| `--crf` | qualité x265 (défaut 18) |
| `--preset` | preset x265 (défaut `slow`) |
| `--overwrite` | écrase les sorties existantes |

## Détection
Une vidéo est signalée si le conteneur, le codec vidéo/audio, le profil/niveau H.264/HEVC, le format de pixel (H.264 10 bits, 4:2:2, 4:4:4) ou la résolution (> 3840×2160) sort des règles du dictionnaire `RULES` dans `lgtv_scan.py`, ou si le fichier est illisible.

**Avertissement :** ces règles sont des hypothèses, non vérifiées contre les spécifications officielles de ce modèle. Ajustez `RULES` selon vos essais.

## Réencodage
- Vidéo : HEVC x265, CRF 18 (visuellement quasi transparent, pas strictement sans perte), 10 bits conservé si la source l'est. Si seuls le conteneur ou l'audio posent problème, le flux vidéo est copié.
- Audio : pistes compatibles copiées ; DTS et autres converties (AC3 640k si > 2 canaux, sinon AAC 192k).
- Sous-titres et chapitres conservés.
- Sortie : `<nom>.lgtv.mkv`, écrite d'abord en `.part.mkv`. Les originaux ne sont jamais modifiés.

## Licence
Double licence :
- **GNU GPL v3** (fichier `LICENSE`) : toute personne peut utiliser, modifier et redistribuer le code gratuitement, à condition que les œuvres dérivées distribuées restent sous GPLv3 (copyleft).
- **Licence commerciale** : tout usage commercial en dehors des termes de la GPLv3 (par ex. intégration dans un produit ou service propriétaire) nécessite un accord écrit préalable de l'auteur.

**Limite importante :** la GPLv3 elle-même autorise l'usage commercial et interdit d'y ajouter des restrictions. Aucune licence open source (au sens OSI) ne peut interdire l'usage commercial. La mention ci-dessus repose donc sur le double licenciement : la GPLv3 reste applicable à qui en respecte les conditions, et l'accord écrit est requis pour s'en affranchir. Si vous voulez interdire strictement l'usage commercial, il faut une licence non open source (par ex. PolyForm Noncommercial). Pour une validation juridique, consultez un juriste.

Contact pour une licence commerciale : erik{dot}louise{at}progx(dot)org
