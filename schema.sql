-- schema.sql
-- Run once to initialise the database (Railway auto-runs this via app.init_db)

CREATE TABLE IF NOT EXISTS tasks (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(255) NOT NULL,
    description TEXT,
    completed   BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sample seed data
INSERT INTO tasks (title, description, completed) VALUES
  ('Set up Railway project',   'Create account, add project, provision Postgres', TRUE),
  ('Deploy Flask app',         'Push to GitHub and link repo to Railway service',  TRUE),
  ('Configure env variables',  'Add DATABASE_URL via Railway Variables tab',       FALSE),
  ('Implement CI/CD pipeline', 'Enable auto-deploy on push to main branch',        FALSE),
  ('Write documentation',      'Complete the 2-3 page reflection report',          FALSE);
