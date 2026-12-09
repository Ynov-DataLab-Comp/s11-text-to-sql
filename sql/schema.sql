-- Base exemple "campus" (fictive) : 6 tables. À adapter si besoin, en gardant 5 à 8 tables.
SET client_min_messages = warning;
DROP TABLE IF EXISTS absences, notes, etudiants, modules, formations, campus CASCADE;

CREATE TABLE campus (
    id          SERIAL PRIMARY KEY,
    ville       TEXT NOT NULL
);

CREATE TABLE formations (
    id          SERIAL PRIMARY KEY,
    nom         TEXT NOT NULL,
    niveau      TEXT NOT NULL CHECK (niveau IN ('Bachelor', 'Mastère')),
    campus_id   INT NOT NULL REFERENCES campus(id)
);

CREATE TABLE modules (
    id            SERIAL PRIMARY KEY,
    nom           TEXT NOT NULL,
    formation_id  INT NOT NULL REFERENCES formations(id),
    ects          INT NOT NULL
);

CREATE TABLE etudiants (
    id                SERIAL PRIMARY KEY,
    prenom            TEXT NOT NULL,
    nom               TEXT NOT NULL,
    formation_id      INT NOT NULL REFERENCES formations(id),
    alternance        BOOLEAN NOT NULL,
    date_inscription  DATE NOT NULL
);

CREATE TABLE notes (
    etudiant_id  INT NOT NULL REFERENCES etudiants(id),
    module_id    INT NOT NULL REFERENCES modules(id),
    note         NUMERIC(4, 2) NOT NULL CHECK (note BETWEEN 0 AND 20),
    date_eval    DATE NOT NULL,
    PRIMARY KEY (etudiant_id, module_id)
);

CREATE TABLE absences (
    id             SERIAL PRIMARY KEY,
    etudiant_id    INT NOT NULL REFERENCES etudiants(id),
    date_absence   DATE NOT NULL,
    justifiee      BOOLEAN NOT NULL
);
