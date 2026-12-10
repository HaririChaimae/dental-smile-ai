CREATE EXTENSION IF NOT EXISTS btree_gist;
SELECT setval(pg_get_serial_sequence('dentists', 'id'), COALESCE((SELECT MAX(id) FROM dentists), 1), true);
SELECT setval(pg_get_serial_sequence('services', 'id'), COALESCE((SELECT MAX(id) FROM services), 1), true);
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'appointments_no_overlap') THEN
        ALTER TABLE appointments ADD CONSTRAINT appointments_no_overlap
        EXCLUDE USING gist (dentist_id WITH =, tsrange(start, "end", '[)') WITH &&)
        WHERE (status = 'confirmed');
    END IF;
END $$;
