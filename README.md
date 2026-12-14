# Santa 2026 — Pure-Rust TriWalk-GOF v4 GitHub Actions Fleet

Flotte parallèle **100 % Pure-Rust** pour Kaggle Santa 2026 : lance **8 runners Linux en parallèle (32 vCPU gratuits)** — ou jusqu'à **20 runners (80 vCPU)** sur repo public — sans jamais stocker de données privées ni de token dans le dépôt.

## Sécurité (important)
Ce dépôt ne contient **aucun token**, **aucune soumission**, ni `puzzles.csv`. Chaque runner télécharge automatiquement `puzzles.csv` et ton dataset privé `landryyoucheu/santa-2026-elf-solver-rust` (v4) via le secret GitHub `KAGGLE_API_TOKEN`.

## Mise en route (2 minutes)
1. Crée un dépôt GitHub et pousse le contenu de ce ZIP :
   ```bash
   git init
   git add .
   git commit -m "Init Santa 2026 Pure-Rust v4 fleet"
   git branch -M main
   git remote add origin https://github.com/<TON_USER>/<TON_REPO>.git
   git push -u origin main
   ```
2. Dans GitHub : **Settings → Secrets and variables → Actions → New repository secret** :
   - Name : `KAGGLE_API_TOKEN`
   - Secret : ton token Kaggle (`KGAT_...`)
3. Va dans l'onglet **Actions → Santa 2026 Pure-Rust v4 Fleet → Run workflow** :
   - Choisis le panel (`60B`, `50B`, `40B`), le mode (`triwalk-gof` ou `fresh-synth`) et le temps par puzzle (ex. `90.0`s).
   - Les **8 shards** tournent en parallèle sur des tranches disjointes, puis le job **`merge-and-verify`** fusionne tous les gains avec `elf_vault`, fait la **double validation exacte** (Rust `u128` + Python `int`), et ne soumet sur Kaggle **que si le gain total atteint `>= 100` instructions (`<= 124 367`)**.
