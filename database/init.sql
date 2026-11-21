-- Exécuté UNE SEULE FOIS, à la première création du volume PostgreSQL.
CREATE TABLE IF NOT EXISTS tasks (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(200) NOT NULL,
    description TEXT         NOT NULL DEFAULT '',
    done        BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

INSERT INTO tasks (title, description) VALUES
    ('Bienvenue sur TaskFlow', 'Ceci est une tâche d''exemple.'),
    ('Ajouter ma première tâche', 'Utilisez le formulaire en haut de la page.');
