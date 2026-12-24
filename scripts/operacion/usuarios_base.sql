-- Permisos de los dos usuarios de la base (D26, ADR 0002): scm_migra es dueño de las tablas y solo lo usan las
-- migraciones; scm_app es el de la aplicación, no puede cambiar tablas ni tocar lo ya escrito en la bitácora y las firmas.
--
-- 1. Con el administrador del clúster, una sola vez (las claves las crea el panel del proveedor, no este archivo):
--      GRANT scm_migra TO CURRENT_USER;                 -- en PostgreSQL gestionado el administrador no es superusuario
--      CREATE DATABASE scm OWNER scm_migra;
--      REVOKE ALL ON DATABASE scm FROM PUBLIC;
--      GRANT CONNECT ON DATABASE scm TO scm_app;
-- 2. Correr las migraciones con scm_migra.
-- 3. Correr este archivo con scm_migra. Se puede repetir; hay que repetirlo después de restaurar un respaldo:
--      psql "<URL de scm_migra>" -v ON_ERROR_STOP=1 -f scripts/operacion/usuarios_base.sql

BEGIN;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO scm_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO scm_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO scm_app;

-- Las tablas que creen las migraciones futuras quedan con lo mismo, sin repetir este archivo
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO scm_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO scm_app;

-- Solo se agregan. El disparador ya lo impide; sin el permiso, tampoco se puede intentar.
-- Si una migración crea otra tabla así, se agrega aquí
REVOKE UPDATE, DELETE ON auditoria_registro, auditoria_imagenfirma FROM scm_app;
-- La aplicación no migra
REVOKE INSERT, UPDATE, DELETE ON django_migrations FROM scm_app;

COMMIT;
