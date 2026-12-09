# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "datasets",
#     "huggingface_hub",
#     "pandas",
# ]
# ///

# S11 · Text-to-SQL pour PostgreSQL · Contrôle et publication du dataset sur le Hub
# Lancer en LOCAL (lit les fichiers du repo) : tâche VS Code "Local : lancer un script"
#   ou  .\local.ps1 -Script scripts\00_dataset.py

import os
import pandas as pd
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 80)

# 00 · Publication du dataset (paires FR + base exemple)

# Config du groupe : lue dans projet.env (passée par job.ps1 / local.ps1)
HF_ORG = os.environ.get("HF_ORG", "ynov")   # défini dans projet.env
GROUPE = os.environ.get("GROUPE", "groupeA")       # défini dans projet.env
MODEL_ID = f"{HF_ORG}/datalab-s11-text-to-sql-{GROUPE}"
DATASET_ID = f"{HF_ORG}/datalab-s11-text-to-sql-dataset-{GROUPE}"
CHECKPOINT = "Qwen/Qwen2.5-Coder-0.5B-Instruct"   # ou Qwen/Qwen2.5-Coder-1.5B-Instruct

# Création des repos dans le resource group Ynov du labo (sinon le Hub refuse l'écriture)
from huggingface_hub import create_repo
RESOURCE_GROUP_ID = os.environ.get("RESOURCE_GROUP_ID") or None
def creer_repo(repo_id, repo_type="model"):
    create_repo(repo_id, repo_type=repo_type, exist_ok=True, resource_group_id=RESOURCE_GROUP_ID)
creer_repo(DATASET_ID, "dataset")
creer_repo(MODEL_ID)

import pandas as pd
df = pd.read_csv("data/paires_fr.csv").dropna()
df = df.drop_duplicates("question")
assert df["sql"].str.strip().str.match(r"(?i)^(select|with)\b").all(), "Uniquement des SELECT"
print(len(df), "paires"); print(df["difficulte"].value_counts())

from datasets import Dataset, DatasetDict
full = Dataset.from_pandas(df[["question", "sql", "difficulte"]], preserve_index=False).shuffle(seed=42)
tmp = full.train_test_split(test_size=0.25, seed=42)
vt = tmp["test"].train_test_split(test_size=0.6, seed=42)
ds = DatasetDict({"train": tmp["train"], "validation": vt["train"], "test": vt["test"]})
print(ds)
ds.push_to_hub(DATASET_ID)

# La base exemple va dans le même repo

from huggingface_hub import upload_folder
upload_folder(repo_id=DATASET_ID, repo_type="dataset", folder_path="sql", path_in_repo="sql")
print("https://huggingface.co/datasets/" + DATASET_ID)

from huggingface_hub import DatasetCard
card = DatasetCard(f"""---
language: [fr]
license: cc-by-4.0
task_categories: [text-generation]
---
# {DATASET_ID}

Dataset créé par le groupe {GROUPE} du Datalab Comp. (YLabs Ynov), projet S11 Text-to-SQL pour PostgreSQL.

## Contenu
Paires question en français / requête PostgreSQL sur la base exemple `sql/schema.sql` (fictive, 6 tables). Colonnes `question`, `sql`, `difficulte`.

## Constitution
(qui a écrit / collecté les données, comment, en combien de temps)

## Limites et biais
(style limité, nombre d'auteurs, couverture des cas, anonymisation)
""")
card.push_to_hub(DATASET_ID)
print("Dataset card publiée : https://huggingface.co/datasets/" + DATASET_ID)
