# Portfolio de Marwen Ben Ahmed

Site statique bilingue, publié sur GitHub Pages à chaque envoi sur `main`. Python 3 suffit pour le construire.

| Je veux changer | Fichier |
|---|---|
| Un texte de l'accueil | `content/fr.json` et `content/en.json` |
| Une étude de cas | `content/etudes.fr.json` et `content/etudes.en.json` |
| Le CV | `content/cv.fr.json` et `content/cv.en.json`, puis `tools/cv.py` |
| L'e-mail ou LinkedIn | `content/site.json` |
| L'apparence | `src/assets/style.css` (couleurs et espacements en tête de fichier) |
| Les schémas des projets | textes dans `fig` de `content/fr.json` et `en.json`, structure dans `src/partials/schemas.html` |

```bash
python3 tools/build.py              # construit dist/
python3 tools/check.py              # contrôle textes, couleurs et liens
python3 tools/build.py --brouillon  # montre les rubriques encore vides
python3 tools/cv.py                 # régénère les CV PDF (demande python-docx et LibreOffice)
python3 tools/medias.py             # régénère les images de partage (demande Playwright)
```

Dans les études de cas, une liste vide (`"results": []`) masque la rubrique en ligne. Remplissez-la dans les deux langues pour l'afficher.
