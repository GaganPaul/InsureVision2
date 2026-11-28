-- Remove the public sample account and its dependent records, plus the
-- sample emergency-service directory that was distributed with the demo.
delete from public.users
where lower(email) = 'nuzair@email.com';

delete from public.services
where id in ('SRV-01', 'SRV-02', 'SRV-03', 'SRV-04', 'SRV-05');
