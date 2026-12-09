-- Données fictives générées (déterministes : mêmes données à chaque chargement)
DO $$ BEGIN PERFORM setseed(0.42); END $$;

INSERT INTO campus (ville) VALUES ('Metz'), ('Nancy'), ('Strasbourg'), ('Lyon');

INSERT INTO formations (nom, niveau, campus_id) VALUES
  ('Informatique', 'Bachelor', 1), ('Data Engineer', 'Mastère', 1), ('Cybersécurité', 'Mastère', 2),
  ('Informatique', 'Bachelor', 2), ('Data & IA', 'Mastère', 3), ('Développement web', 'Bachelor', 4);

INSERT INTO modules (nom, formation_id, ects)
SELECT m.nom, f.id, m.ects
FROM formations f
CROSS JOIN (VALUES ('SQL avancé', 4), ('Python', 5), ('Gestion de projet', 3), ('Anglais', 2), ('Cloud', 4)) AS m(nom, ects);

INSERT INTO etudiants (prenom, nom, formation_id, alternance, date_inscription)
SELECT (ARRAY['Léa','Hugo','Chloé','Lucas','Inès','Nathan','Manon','Yanis','Camille','Adam','Sarah','Théo'])[1 + (g % 12)],
       (ARRAY['Martin','Bernard','Petit','Robert','Richard','Durand','Moreau','Laurent','Simon','Michel'])[1 + (g % 10)],
       1 + (g % 6),
       random() < 0.6,
       DATE '2023-09-01' + ((g * 37) % 700)
FROM generate_series(1, 240) AS g;

INSERT INTO notes (etudiant_id, module_id, note, date_eval)
SELECT e.id, m.id, round((6 + random() * 14)::numeric, 2), DATE '2024-01-15' + (m.id % 120)
FROM etudiants e JOIN modules m ON m.formation_id = e.formation_id;

INSERT INTO absences (etudiant_id, date_absence, justifiee)
SELECT 1 + floor(random() * 240)::int, DATE '2024-09-02' + floor(random() * 200)::int, random() < 0.5
FROM generate_series(1, 600);
