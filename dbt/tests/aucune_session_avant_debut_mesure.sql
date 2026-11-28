-- Rien n'est mesuré avant debut_mesure (purge des transcripts) : une session antérieure
-- contredirait la règle affichée sur la page et le début du calendrier. Rend ces sessions.
select session, jour
from {{ ref('stg_sessions') }}
where jour < cast('{{ var("debut_mesure") }}' as date)
