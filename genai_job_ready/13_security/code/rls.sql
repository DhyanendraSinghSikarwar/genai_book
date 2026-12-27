-- Row level security: the database filters tenants even if the query forgets. Postgres 16.
\set QUIET 1
\pset footer off
DROP VIEW IF EXISTS all_docs;
DROP TABLE IF EXISTS docs;
DROP ROLE IF EXISTS helpdesk_app;
CREATE ROLE helpdesk_app LOGIN;                       -- not superuser, not the table owner
-- After SET LOCAL ends the setting reads as '', so a row with tenant '' must be impossible.
CREATE TABLE docs(id text, tenant text NOT NULL CHECK (tenant <> ''), body text);
INSERT INTO docs VALUES ('A1','acme','leave policy'), ('G1','globex','merger memo');
GRANT SELECT, INSERT ON docs TO helpdesk_app;
ALTER TABLE docs ENABLE ROW LEVEL SECURITY;
ALTER TABLE docs FORCE ROW LEVEL SECURITY;            -- also bind the owner
CREATE POLICY by_tenant ON docs
  USING (tenant = current_setting('app.tenant', true))
  WITH CHECK (tenant = current_setting('app.tenant', true));

\echo '1. superuser or owner check: a superuser bypasses RLS'
SELECT id FROM docs ORDER BY id;
SET ROLE helpdesk_app;
\echo '2. app role, tenant not set: no rows'
SELECT id FROM docs;
\echo '3. app role, tenant acme, query with no WHERE clause'
BEGIN;
SET LOCAL app.tenant = 'acme';
SELECT id FROM docs;
\echo '4. writing into another tenant is refused'
INSERT INTO docs VALUES ('X','globex','planted');
ROLLBACK;
\echo '5. after the transaction the setting is gone (safe with connection pools)'
SELECT id FROM docs;

-- Two limits of this design. Know them before you rely on it.
\echo '6. LIMIT: whoever can run SQL as the app role can choose any tenant'
BEGIN;
SET LOCAL app.tenant = 'globex';      -- injected or model-written SQL can do this too
SELECT id FROM docs;
ROLLBACK;
RESET ROLE;
CREATE VIEW all_docs AS SELECT * FROM docs;   -- runs with its OWNER's rights (a superuser here)
GRANT SELECT ON all_docs TO helpdesk_app;
SET ROLE helpdesk_app;
\echo '7. LIMIT: a normal view can go around RLS (tenant not set, yet rows appear)'
SELECT id FROM all_docs ORDER BY id;
RESET ROLE;
ALTER VIEW all_docs SET (security_invoker = true);     -- Postgres 15 and later
SET ROLE helpdesk_app;
\echo '8. with security_invoker the policy applies again: no rows'
SELECT id FROM all_docs;
