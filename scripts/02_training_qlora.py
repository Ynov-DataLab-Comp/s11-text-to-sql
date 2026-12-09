# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "accelerate",
#     "bitsandbytes",
#     "datasets",
#     "huggingface_hub",
#     "pandas",
#     "peft",
#     "protobuf",
#     "psycopg2-binary",
#     "sentencepiece",
#     "torch",
#     "transformers",
#     "trl",
# ]
# ///

# S11 · Text-to-SQL pour PostgreSQL · Fine-tuning + publication du modèle
# Lancer sur GPU Hugging Face : tâche VS Code "HF Job : lancer un script"
#   ou  .\job.ps1 -Script scripts\02_training_qlora.py -Flavor a10g-small

import os
import pandas as pd
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30); pd.set_option("display.max_colwidth", 80)

# 02 · Fine-tuning QLoRA
# Modèle chargé en **4 bits** (quantization) + adaptateurs **LoRA** entraînés avec TRL `SFTTrainer`.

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
creer_repo(MODEL_ID + "-lora")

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

# Données d'entraînement au format conversation
# Option : ajouter des exemples anglais de `b-mc2/sql-create-context` (`N_EXTRA`) si les paires FR ne suffisent pas.

from datasets import concatenate_datasets, load_dataset
N_EXTRA = 0   # ex. 2000
train = ds["train"].map(lambda ex: {"messages": messages(ex["question"], ex["sql"])}, remove_columns=ds["train"].column_names)
if N_EXTRA:
    extra = load_dataset("b-mc2/sql-create-context", split="train").shuffle(seed=42).select(range(N_EXTRA))
    extra = extra.map(lambda ex: {"messages": [{"role": "system", "content": SYSTEME},
                                               {"role": "user", "content": f"Schéma :\n{ex['context']}\n\nQuestion : {ex['question']}"},
                                               {"role": "assistant", "content": ex["answer"]}]},
                      remove_columns=extra.column_names)
    train = concatenate_datasets([train, extra]).shuffle(seed=42)
valid = ds["validation"].map(lambda ex: {"messages": messages(ex["question"], ex["sql"])}, remove_columns=ds["validation"].column_names)
print(train)

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig, prepare_model_for_kbit_training
from trl import SFTTrainer, SFTConfig

tok = AutoTokenizer.from_pretrained(CHECKPOINT)
bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True)
model = AutoModelForCausalLM.from_pretrained(CHECKPOINT, quantization_config=bnb, device_map="auto")
model = prepare_model_for_kbit_training(model)
lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
cfg_sft = SFTConfig(output_dir="outputs", num_train_epochs=3, per_device_train_batch_size=4, gradient_accumulation_steps=4,
                    learning_rate=2e-4, warmup_ratio=0.05, lr_scheduler_type="cosine", fp16=True, logging_steps=10,
                    eval_strategy="epoch", save_strategy="epoch", save_total_limit=1, max_length=1024, report_to="none")
trainer = SFTTrainer(model=model, args=cfg_sft, train_dataset=train, eval_dataset=valid, processing_class=tok, peft_config=lora)
trainer.model.print_trainable_parameters()
trainer.train()

# Publication
# Adaptateur LoRA → `MODEL_ID-lora` ; modèle fusionné en fp16 (pour `03` et le Space) → `MODEL_ID`.

trainer.model.push_to_hub(MODEL_ID + "-lora")
from peft import PeftModel
base = AutoModelForCausalLM.from_pretrained(CHECKPOINT, torch_dtype=torch.float16, device_map="auto")
merged = PeftModel.from_pretrained(base, MODEL_ID + "-lora").merge_and_unload()
merged.push_to_hub(MODEL_ID); tok.push_to_hub(MODEL_ID)
print("https://huggingface.co/" + MODEL_ID)

# Journal des essais
# | Essai | modèle | N_EXTRA | r | lr | epochs | % correct val | remarque |
# |---|---|---|---|---|---|---|---|
# | 1 | 0.5B | 0 | 16 | 2e-4 | 3 | | |
