-- Fase 3.2 (guia Claude): cerrar insercion publica en msk_herbs.
-- NO ejecutar sin aprobacion de Ken y sin export previo de la tabla.
-- La lectura publica se mantiene; el scraper debe usar service_role
-- desde variable de entorno local (nunca en el repo).
DROP POLICY IF EXISTS "Allow public inserts" ON public.msk_herbs;

-- Verificacion (debe devolver solo la politica de SELECT):
-- SELECT policyname, cmd FROM pg_policies
--  WHERE schemaname = 'public' AND tablename = 'msk_herbs';
