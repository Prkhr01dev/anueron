-- PostgreSQL runs this once, when the database is first created. The app's role is not a
-- superuser, because superusers read past row-level security.
\getenv password APP_DATABASE_PASSWORD
CREATE ROLE anueron LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD :'password';
-- Migration 0007 uses these to keep businesses apart, and this login may not create roles. It can
-- switch to one of them but inherits nothing, so a query that names none sees no business.
CREATE ROLE anueron_app NOLOGIN;
CREATE ROLE anueron_lookup NOLOGIN;
CREATE ROLE anueron_operator NOLOGIN;
GRANT anueron_app, anueron_lookup, anueron_operator TO anueron WITH INHERIT FALSE, SET TRUE;
CREATE DATABASE anueron OWNER anueron;
REVOKE ALL ON DATABASE anueron FROM PUBLIC;
