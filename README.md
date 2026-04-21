# pdf-watermark

CLI pour ajouter un filigrane diagonal en mosaïque sur des PDFs. Le filigrane est rasterisé en image — il est visible mais **non sélectionnable** dans un lecteur PDF.

## Prérequis

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)

## Installation

```bash
uv sync
```

## Utilisation

### Filigraner un ou plusieurs fichiers

```bash
uv run pdf-watermark apply fichier.pdf --text "CONFIDENTIEL"
uv run pdf-watermark apply dossier/ --text "CONFIDENTIEL"
```

Output par défaut : `fichier_watermark.pdf` / `dossier_watermark/`

### Options

| Option | Alias | Description | Défaut |
|---|---|---|---|
| `--text` | `-t` | Texte du filigrane | `CONFIDENTIAL` |
| `--output` | `-o` | Fichier ou dossier de sortie | — |
| `--suffix` | `-s` | Suffixe ajouté au dossier de sortie | `watermark` |
| `--merge` | `-f` | Fusionner tous les PDFs en un seul fichier | `false` |

### Exemple — dossier de location

```bash
# Filigraner tous les PDFs d'un dossier de candidature
uv run pdf-watermark apply "33-rue-croix-baragnon-toulouse/" \
  --text "EXCLUSIVEMENT POUR LA LOCATION 33 RUE CROIX BARAGNON TOULOUSE" \
  --output "33-rue-croix-baragnon-toulouse_watermark"
```

### Convertir des images en PDF

```bash
uv run pdf-watermark import-images photo1.jpg photo2.png --output sortie.pdf
```
