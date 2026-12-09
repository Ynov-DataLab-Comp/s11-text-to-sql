# Cahier des charges · S11 Text-to-SQL pour PostgreSQL

- **Groupe** :
- **Membres** :
- **Validé par le directeur de labo le** :

## Contexte
Des métiers non techniques veulent interroger une base PostgreSQL sans connaître le SQL.

## Objectif
Fine-tuner un petit LLM qui génère une requête SQL valide à partir d'une question en français, sur un schéma donné.

## Périmètre
| Dans le périmètre | Hors périmètre |
|---|---|
| Une base exemple (5 à 8 tables), environ 300 paires FR, LoRA et quantization 4 bits, démo Gradio | Requêtes d'écriture (INSERT, UPDATE, DELETE), schémas inconnus |

## Données
Base exemple fournie (`sql/schema.sql` + `sql/seed.sql`, 6 tables, à adapter) + environ 300 paires question FR / SQL rédigées par le groupe (`data/paires_fr.csv`) + éventuellement un sous-ensemble de `b-mc2/sql-create-context` (anglais). Dataset publié sur le Hub.

## Solution technique
| | |
|---|---|
| Modèle de base | `Qwen/Qwen2.5-Coder-0.5B-Instruct` |
| Techniques | LoRA / PEFT, quantization 4 bits (QLoRA) |
| Métrique | % de requêtes qui s'exécutent et renvoient le bon résultat |
| Démo | Space Gradio |

## Critères de réussite
- [ ] ≥ 60 % de requêtes qui s'exécutent et donnent le bon résultat
- [ ] Comparaison avec le modèle de base

## Découpage
| Demi-journée | Contenu |
|---|---|
| 1 | Analyse du sujet et validation du cahier des charges, création de la base exemple, baseline du modèle de base |
| 2 | Création des paires FR, publication du dataset, script d'évaluation par exécution |
| 3 | Fine-tuning LoRA et quantization, itérations |
| 4 | Évaluation finale, model card, publication et Space, REX et mémoire technique |

## Points d'attention
- Exécuter les requêtes générées uniquement en lecture seule sur la base exemple.

## Répartition des rôles
| Membre | Rôle principal | Notebook / fichier |
|---|---|---|
| | | |
| | | |
| | | |
