import re
import gradio as gr
from huggingface_hub import hf_hub_download
from transformers import pipeline

MODEL_ID = "datalab-comp-ynov/s11-text-to-sql-groupeA"            # à adapter
DATASET_ID = "datalab-comp-ynov/s11-text-to-sql-dataset-groupeA"  # à adapter
SCHEMA_TXT = open(hf_hub_download(DATASET_ID, "sql/schema.sql", repo_type="dataset"), encoding="utf-8").read()
SYSTEME = "Tu es un expert PostgreSQL. Réponds uniquement par une requête SQL SELECT valide pour le schéma donné, sans explication."
gen = pipeline("text-generation", model=MODEL_ID)

def sql(question):
    msgs = [{"role": "system", "content": SYSTEME},
            {"role": "user", "content": f"Schéma :\n{SCHEMA_TXT}\n\nQuestion : {question}"}]
    out = gen(msgs, max_new_tokens=200, do_sample=False)[0]["generated_text"][-1]["content"]
    bloc = re.search(r"```(?:sql)?\s*(.*?)```", out, re.S | re.I)
    return (bloc.group(1) if bloc else out).strip()

with gr.Blocks(title="Text-to-SQL pour PostgreSQL") as demo:
    gr.Markdown("# Text-to-SQL pour PostgreSQL\nTransformer une question en français en requête SQL. Lien direct avec la certif PostgreSQL. Les requêtes ne sont pas exécutées dans cette démo.")
    q = gr.Textbox(label="Question en français")
    out = gr.Code(language="sql", label="Requête générée")
    q.submit(sql, q, out); gr.Button("Générer").click(sql, q, out)
    gr.Examples(["Combien d'étudiants sont en alternance à Metz ?", "Quelle est la moyenne en Python par formation ?"], q)
    with gr.Accordion("Schéma de la base", open=False):
        gr.Code(SCHEMA_TXT, language="sql")
demo.launch()
