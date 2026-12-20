# PyMentor — Assistant intelligent de revue de code Python

PyMentor est une application web locale (Flask) qui aide à la revue de code Python. Vous collez votre code ou importez un fichier `.py`, et vous obtenez :

- un **résumé** du programme et une **explication** adaptée à votre niveau (Débutant, Intermédiaire, Expérimenté) ;
- la liste des **problèmes classés par gravité** (critique, avertissement, suggestion) ;
- des **recommandations justifiées** (raison, bénéfice, précautions) ;
- une **version améliorée** du code, avec un diff avant / après ;
- un **score de qualité /100**, une note de A à E et un export du rapport en Markdown.

> **Principe directeur : le code soumis n'est jamais exécuté.** Tout repose sur l'analyse statique (`ast`, `symtable`, [Ruff](https://docs.astral.sh/ruff/)), complétée au choix par un modèle de langage.

Projet réalisé par **Mouhieddine Bouktib** (groupe 5IASD G6) à l'École Marocaine des Sciences de l'Ingénieur (EMSI), année universitaire 2026–2027.

---

## Sommaire

1. [Installation rapide](#installation-rapide)
2. [Moteurs d'explication](#moteurs-dexplication)
3. [Configuration](#configuration)
4. [Utilisation](#utilisation)
5. [Fonctionnement](#fonctionnement)
6. [Sécurité](#sécurité)
7. [API](#api)
8. [Structure du dépôt](#structure-du-dépôt)
9. [Tests](#tests)
10. [Limites connues](#limites-connues)

---

## Installation rapide

Prérequis : Python 3.12 (version utilisée pour les mesures du projet) et `pip`.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # puis ouvrir http://127.0.0.1:5000
pytest -q                        # lance les 11 tests
```

Dépendances principales : `flask` (3.0 ou plus), `ruff` (0.5 ou plus), `pytest` (8.0 ou plus). Le paquet `anthropic` (0.40 ou plus) est optionnel : il n'est importé que si une clé API est saisie.

L'interface est ensuite accessible sur <http://127.0.0.1:5000>. Le serveur n'écoute que sur `127.0.0.1`.

---

## Moteurs d'explication

Le choix du moteur est automatique et se pilote depuis la barre latérale de l'interface :

| Situation | Moteur utilisé |
|---|---|
| Une clé API Anthropic est collée dans le champ | **Claude** (API Anthropic) |
| Le champ de clé est vide et Ollama est joignable | **Ollama** en local (`localhost:11434`) |
| Aucun des deux n'est disponible | **Analyse locale** (`ast` + Ruff) |

Pour utiliser Ollama :

```bash
ollama pull llama3.2
ollama serve
```

Toute erreur d'un moteur IA (réseau, JSON invalide, quota, modèle absent) provoque un **repli automatique sur l'analyse locale**, sans interrompre la revue : l'application fonctionne donc toujours, même hors ligne et sans clé.

En mode local, l'explication est produite sans IA : résumé chiffré (fonctions, classes, boucles, conditions), modules importés, signatures, recommandations issues d'un dictionnaire de 30 règles, et code amélioré limité aux corrections automatiques sûres de Ruff.

---

## Configuration

| Paramètre | Valeur par défaut | Comment le modifier |
|---|---|---|
| Port du serveur | `5000` | variable d'environnement `PORT` |
| Modèle Claude | `claude-sonnet-5-5` | variable d'environnement `REVIEW_MODEL` |
| Adresse Ollama | `http://localhost:11434` | champ de la barre latérale |
| Modèle Ollama | `llama3.2` | champ de la barre latérale |
| Taille maximale du code | 300 Ko (requête Flask limitée à 600 Ko) | — |
| Mode debug Flask | désactivé | — |

Exemple :

```bash
PORT=8080 REVIEW_MODEL=claude-sonnet-5-5 python app.py
```

Seuils de qualité utilisés par l'analyse : fonction de 40 lignes maximum, imbrication de 3 niveaux maximum, complexité cyclomatique de 10 maximum. Règles Ruff activées : `E`, `F`, `W`, `B`, `SIM`, `C4` (`E501`, longueur de ligne, ignorée).

---

## Utilisation

1. Choisissez votre **niveau d'explication** dans la barre latérale.
2. (Facultatif) Collez votre **clé API Anthropic** pour utiliser Claude, ou laissez le champ vide pour Ollama / le mode local.
3. **Saisissez** du code ou **importez** un fichier `.py` (glisser-déposer possible).
4. Cliquez sur **Analyser le code** (ou `Ctrl+Entrée`).
5. Consultez les résultats : indicateurs, résumé, explication, problèmes filtrables par gravité, recommandations, code amélioré (diff ou code complet, bouton Copier).
6. **Exportez** le rapport complet en Markdown (`rapport_revue.md`).

Raccourcis de la zone de saisie : `Tab` insère 4 espaces, `Ctrl+Entrée` lance l'analyse. Le bouton « Charger un exemple » remplit la zone avec un code de démonstration.

---

## Fonctionnement

Chaîne de traitement d'une revue :

```
Entrée → Syntaxe → Analyse statique → Explication → Rapport
(.py ou   ast.parse   ast + symtable    Claude, Ollama   score, note,
 texte)   sans         + Ruff            ou mode local    diff, export
          exécution
```

- **Syntaxe** : le code est d'abord analysé par `ast.parse`. En cas d'erreur de syntaxe, la revue s'arrête avec une seule erreur critique localisée.
- **Erreurs d'exécution** (sans lancer le code) : `NameError`, `UnboundLocalError`, `TypeError`, `ZeroDivisionError`, appels avec des arguments incompatibles, `return` hors fonction, etc.
- **Qualité** : fonctions trop longues, imbrication, complexité cyclomatique, `eval` / `exec`, arguments par défaut mutables, `except:` nu, docstrings manquantes, noms ambigus, blocs dupliqués.
- **Ruff** : appelé en sous-processus sur l'entrée standard ; s'il est absent, ses résultats sont vides et l'interface affiche un message d'installation.
- **Fusion** : les trois sources sont dédoublonnées sur le couple (ligne, règle), puis triées par gravité et par ligne.

### Score et note

```
Score = max(0 ; 100 − 15·nc − 5·na − 2·ns)
```

où `nc`, `na` et `ns` sont le nombre de problèmes critiques, d'avertissements et de suggestions.

| Note | A | B | C | D | E |
|---|---|---|---|---|---|
| Score | 90 et plus | 75 à 89 | 60 à 74 | 40 à 59 | moins de 40 |

### Code amélioré « vérifié »

Un code amélioré n'est présenté comme **vérifié** que si sa syntaxe est valide et si le nombre de problèmes critiques détectés par Ruff n'augmente pas. Ce statut signifie « code valide et non aggravé », **pas** « code correct » : il ne prouve pas que le comportement du programme est conservé.

---

## Sécurité

PyMentor reçoit du code non fiable et peut l'envoyer à un service externe. Les contrôles sont appliqués côté serveur :

- **Aucune exécution** : le code est seulement analysé (`ast.parse`, `symtable`, Ruff), jamais importé ni lancé.
- **Contrôle des fichiers** : extension `.py` obligatoire, 300 Ko maximum, rejet des octets nuls (binaires), encodage UTF-8 exigé.
- **Masquage des secrets** : mots de passe, tokens, clés `api_key`, clés `sk-...`, `AKIA...` (AWS) et `ghp_...` (GitHub) sont remplacés par `<SECRET_MASQUE>` avant tout envoi à une IA, avec un avertissement affiché.
- **Injection par le code** : le prompt système indique que le code est une donnée et interdit d'obéir aux instructions qu'il contient.
- **En-têtes HTTP** : `Content-Security-Policy` stricte (`self`, `frame-ancestors: none`), `nosniff`, `Cache-Control: no-store`.
- **Adresse Ollama** : seuls les schémas `http` et `https` sont acceptés.
- **Affichage** : tout texte issu de l'analyse ou de l'IA est échappé en HTML avant le rendu.

Le code soumis est analysé localement ; il n'est transmis à un service externe que si une clé API Anthropic est saisie.

---

## API

| Route | Rôle |
|---|---|
| `GET /` | Page unique de l'application |
| `GET /api/status` | Indique si Ruff est installé et fournit l'adresse et le modèle Ollama par défaut |
| `GET /api/ollama/models` | Liste les modèles Ollama installés ou signale que le serveur est injoignable |
| `POST /api/review` | Lance la revue (requête multipart : champ `code` ou fichier `file`, niveau, option IA, clé API, paramètres Ollama) |

`POST /api/review` renvoie le score, la note, les problèmes, les recommandations, le code amélioré, le diff et le rapport Markdown. Codes d'erreur : `400` si l'entrée est invalide, `413` si elle est trop volumineuse.

---

## Structure du dépôt

| Élément | Rôle |
|---|---|
| `app.py` | Serveur Flask, routes, en-têtes de sécurité, contrôle des fichiers requis au démarrage |
| `service.py` | Logique de requête : validation des entrées, appel du pipeline, construction du rapport |
| `pipeline.py` | Orchestration : syntaxe, analyse statique, explication, code amélioré vérifié |
| `analyzer/` | `errors`, `metrics`, `linter`, `security`, `syntax_checker`, `models` |
| `ai/` | `explainer` (Claude, Ollama, mode local) et `prompts` |
| `report/builder.py` | Rapport Markdown et diff avant / après |
| `static/` | Interface : `index.html`, `app.js`, `style.css` (JavaScript natif, sans dépendance externe) |
| `tests/` | `test_review.py` (11 tests) et `samples/` (8 fichiers d'exemples) |

Au démarrage, `app.py` vérifie la présence des fichiers indispensables et s'arrête avec un message en français si l'archive a été extraite de façon incomplète.

---

## Tests

```bash
pytest -q
```

La suite `tests/test_review.py` compte 11 tests (environ 0,18 s) qui couvrent : syntaxe et fichier vide, code correct, détection des problèmes de qualité, erreurs d'exécution, absence de fausse alerte sur du code valide, validation des entrées et masquage des secrets, **non-exécution du code soumis**, et API Flask (routes, erreurs 400, en-tête CSP).

Résultats mesurés en mode local sur les exemples (Python 3.12.3, Ruff 0.17.7) :

| Fichier | Problèmes | Critiques | Score | Note |
|---|---|---|---|---|
| `good.py` | 0 | 0 | 100 | A |
| `clean_tricky.py` | 3 | 0 | 94 | A |
| `bad_names.py` | 7 | 0 | 77 | B |
| `long_dup.py` | 7 | 1 | 61 | C |
| `runtime_errors.py` | 22 | 7 | 0 | E |

---

## Limites connues

- L'évaluation porte sur huit petits fichiers écrits pour les tests, pas sur un corpus de programmes réels : elle ne mesure ni rappel ni précision au sens statistique.
- Les moteurs Claude et Ollama n'ont pas été évalués ; leur fonctionnement est décrit d'après le code.
- Une même faute peut être signalée plusieurs fois (par `ast` et par Ruff).
- Le statut « vérifié » du code amélioré ne recompte que les erreurs critiques de Ruff, pas celles du module `errors.py`.
- En mode local, le code amélioré ne corrige presque rien (corrections automatiques sûres de Ruff uniquement).
- Les erreurs dépendant des valeurs ou des types (attribut absent, mauvais type passé à une fonction) ne sont pas détectées : l'analyse est purement statique.
- Thème sombre uniquement.

Pistes d'amélioration : recompter `detect_errors()` sur le code amélioré, mesurer le rappel sur un corpus réel avec erreurs injectées, tester les moteurs IA avec des doubles simulés, regrouper les doublons, ajouter un thème clair.

---

## Références

- Python Software Foundation, modules [`ast`](https://docs.python.org/3.12/library/ast.html) et [`symtable`](https://docs.python.org/3.12/library/symtable.html).
- Astral, [Ruff](https://docs.astral.sh/ruff/).
- Pallets Projects, [Flask](https://flask.palletsprojects.com/).
- Anthropic, [Messages API](https://docs.claude.com).
- Ollama, API reference (`/api/chat`, `/api/tags`).
- McCabe, T. J., *A Complexity Measure*, IEEE Transactions on Software Engineering, 1976.
- van Rossum, G., Warsaw, B., Coghlan, N., *PEP 8 — Style Guide for Python Code*, 2001.
