---
title: S11 Text-to-SQL
emoji: 🐘
colorFrom: blue
colorTo: green
sdk: gradio
app_file: app.py
pinned: false
---

Démo du projet S11 (Datalab Comp. · YLabs Ynov) : Transformer une question en français en requête SQL. Lien direct avec la certif PostgreSQL.

Pour publier : créer un Space Gradio `ynov/datalab-s11-text-to-sql-<groupe>-demo`, puis y pousser le contenu de ce dossier
(`hf repo create ynov/datalab-s11-text-to-sql-<groupe>-demo --repo-type space --space-sdk gradio --resource-group-id <ID>` puis `hf upload ynov/datalab-s11-text-to-sql-<groupe>-demo app/ . --repo-type space`).
Sur un Space CPU gratuit, la génération prend quelques secondes (modèle 0,5B).
