# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "accelerate",
#     "datasets",
#     "huggingface_hub",
#     "pandas",
#     "protobuf",
#     "psycopg2-binary",
#     "sentencepiece",
#     "torch",
#     "transformers",
# ]
# ///

# S11 · Text-to-SQL pour PostgreSQL · Évaluation, figures, analyse d'erreurs
# Lancer sur GPU Hugging Face : tâche VS Code "HF Job : lancer un script"
#   ou  .\job.ps1 -Script scripts\03_evaluation.py -Flavor a10g-small

import os
import pandas as pd
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 80)

# 03 · Évaluation par exécution
# % de requêtes qui s'exécutent (en lecture seule) et renvoient le même résultat que la requête gold, modèle de base vs fine-tuné.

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
creer_repo(MODEL_ID)

import pandas as pd
from datasets import load_dataset
ds = load_dataset(DATASET_ID)
print(ds)

# PostgreSQL installé dans le conteneur du job + base exemple récupérée depuis le dataset du groupe
import subprocess, shutil
from huggingface_hub import hf_hub_download
subprocess.run("apt-get -qq update && apt-get -qq install -y postgresql > /dev/null", shell=True, check=True)
subprocess.run("service postgresql start", shell=True, check=True)
for f in ["schema.sql", "seed.sql"]:
    shutil.copy(hf_hub_download(DATASET_ID, f"sql/{f}", repo_type="dataset"), f"/tmp/{f}")
with open("/tmp/roles.sql", "w") as fh:
    fh.write("CREATE ROLE lecteur LOGIN PASSWORD 'lecteur'; GRANT SELECT ON ALL TABLES IN SCHEMA public TO lecteur;")

def psql(args):
    subprocess.run(["su", "postgres", "-c", "psql -q -v ON_ERROR_STOP=1 " + args], check=True)

psql("-c 'DROP DATABASE IF EXISTS campus;'")
psql("-c 'DROP ROLE IF EXISTS lecteur;'")
psql("-c 'CREATE DATABASE campus;'")
for f in ["schema.sql", "seed.sql", "roles.sql"]:
    psql(f"-d campus -f /tmp/{f}")
SCHEMA_TXT = open("/tmp/schema.sql", encoding="utf-8").read()
print("Base campus prête (rôle lecteur en lecture seule)")

import psycopg2, re
from decimal import Decimal

def executer(sql):
    """Exécute en LECTURE SEULE (rôle lecteur + transaction read-only + timeout). Renvoie (lignes, erreur)."""
    if not re.match(r"^\s*(select|with)\b", sql, re.I):
        return None, "requête refusée (pas un SELECT)"
    conn = psycopg2.connect(dbname="campus", user="lecteur", password="lecteur", host="localhost")
    conn.set_session(readonly=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SET statement_timeout = 5000")
            cur.execute(sql)
            return cur.fetchall(), None
    except Exception as e:
        return None, type(e).__name__
    finally:
        conn.rollback(); conn.close()

def normaliser(rows):
    norm = lambda v: round(float(v), 2) if isinstance(v, (float, Decimal)) else v
    return sorted((tuple(norm(v) for v in r) for r in rows), key=repr)

def meme_resultat(sql_pred, sql_gold):
    gold, _ = executer(sql_gold)
    pred, err = executer(sql_pred)
    if err: return False, err
    return normaliser(pred) == normaliser(gold), "ok" if normaliser(pred) == normaliser(gold) else "résultat différent"

SYSTEME = "Tu es un expert PostgreSQL. Réponds uniquement par une requête SQL SELECT valide pour le schéma donné, sans explication."

def messages(question, sql=None):
    m = [{"role": "system", "content": SYSTEME},
         {"role": "user", "content": f"Schéma :\n{SCHEMA_TXT}\n\nQuestion : {question}"}]
    if sql is not None:
        m.append({"role": "assistant", "content": sql})
    return m

def extraire_sql(txt):
    bloc = re.search(r"```(?:sql)?\s*(.*?)```", txt, re.S | re.I)
    txt = bloc.group(1) if bloc else txt
    return txt.strip().split(";")[0] + ";"

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

def charger(model_id):
    tok = AutoTokenizer.from_pretrained(model_id)
    m = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=torch.float16, device_map="auto").eval()
    return tok, m

def generer(tok, m, question):
    ids = tok.apply_chat_template(messages(question), add_generation_prompt=True, return_tensors="pt").to(m.device)
    with torch.no_grad():
        out = m.generate(ids, max_new_tokens=200, do_sample=False)
    return extraire_sql(tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True))

def evaluer(model_id, split="test"):
    tok, m = charger(model_id)
    lignes = []
    for ex in ds[split]:
        sql = generer(tok, m, ex["question"])
        ok, detail = meme_resultat(sql, ex["sql"])
        lignes.append({"question": ex["question"], "difficulte": ex["difficulte"], "sql_gold": ex["sql"], "sql_genere": sql, "ok": ok, "detail": detail})
    df = pd.DataFrame(lignes)
    print(f"{model_id} : {df.ok.mean():.1%} de requêtes correctes")
    return df

from huggingface_hub import upload_file
def publier_figure(path):
    """Envoie une figure / un CSV dans le repo du modèle (dossier eval/) pour la récupérer et la mettre dans docs/figures/."""
    upload_file(path_or_fileobj=path, path_in_repo=f"eval/{path}", repo_id=MODEL_ID)
    print("→", f"https://huggingface.co/{MODEL_ID}/blob/main/eval/{path}")

base = evaluer(CHECKPOINT)
ft = evaluer(MODEL_ID)
comp = pd.DataFrame({"base": base.groupby("difficulte").ok.mean(), "fine-tuné": ft.groupby("difficulte").ok.mean()})
comp.loc["TOTAL"] = [base.ok.mean(), ft.ok.mean()]
comp = (comp * 100).round(1)
comp.to_csv("execution_accuracy.csv"); publier_figure("execution_accuracy.csv")
print(comp)

# Analyse d'erreurs
# Types : requête invalide (erreur SQL), mauvaise table / colonne, mauvais filtre, mauvaise agrégation, résultat juste mais ordre / colonnes en trop...

print(ft["detail"].value_counts())

print(ft[~ft.ok][["question", "sql_gold", "sql_genere", "detail"]])
