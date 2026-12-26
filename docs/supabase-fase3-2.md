# Fase 3.2 — Cerrar inserción pública en Supabase (preparado, NO ejecutado)

Estado: preparación en repo. Nada se ejecutó contra producción; no se usaron
credenciales. Lo ejecuta/aprueba Ken con sus credenciales (guía §5.2, §12).

## Antes
1. Exportar la tabla `msk_herbs` completa a un archivo fuera del repo.
2. Confirmar que el scraper local tiene `SUPABASE_SERVICE_ROLE_KEY` en su
   entorno (variable de entorno, nunca en código ni en el historial).
   La clave que estuvo escrita en `scraper_supabase.py` debe rotarse en el
   panel de Supabase, porque ya forma parte del historial de git.

## Ejecución (Ken, SQL Editor de Supabase)
Ejecutar `migrations/001_close_public_inserts.sql`.

## Verificación
```sql
SELECT policyname, cmd FROM pg_policies
 WHERE schemaname = 'public' AND tablename = 'msk_herbs';
```
Debe quedar solo la política de SELECT. Probar que un INSERT con la clave
publicable (anon) es rechazado y que la app sigue leyendo.

## Reversa
`migrations/001_close_public_inserts.reverse.sql` (solo emergencia).

## Pendiente de decisión (Fase 3.1, licencia MSK)
No ampliar el scraper ni publicar más texto copiado de MSK hasta decidir:
(a) permiso escrito, (b) registros estructurados propios con enlace, o
(c) MSK solo como enlace de consulta. Recomendación de la guía: (b).
