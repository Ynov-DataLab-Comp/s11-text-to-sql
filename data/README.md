# Paires question FR / SQL (~300)

`paires_fr.csv` : `question` (français, formulée comme un utilisateur métier), `sql` (requête gold qui répond à la question sur `sql/schema.sql`), `difficulte` (facile / moyen / difficile).

- Les 10 premières lignes sont des exemples valides : les garder.
- Varier les formulations ("combien", "donne-moi", "liste", fautes de frappe...) et les difficultés (filtres, jointures, GROUP BY, HAVING, sous-requêtes, dates).
- Uniquement des SELECT. Chaque requête gold doit s'exécuter : `01_baseline` vérifie toutes les paires.
- Si la question implique un ordre ("les 5 premiers"), mettre ORDER BY + un critère de départage (`e.id`) pour que le résultat soit stable.
