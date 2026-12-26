-- Reversa de 001_close_public_inserts.sql (solo emergencia, reabre el agujero).
CREATE POLICY "Allow public inserts" ON public.msk_herbs
  FOR INSERT WITH CHECK (true);
