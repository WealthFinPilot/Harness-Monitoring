-- Rattachement d'une session à un contrat, avec la part de la session qui lui revient. Les parts
-- d'une session rattachée somment à 1 (contrôlé à l'ingestion) : une session n'est jamais comptée
-- deux fois. Une session sans ligne n'est rattachée à aucun jalon.
select session, contrat, part
from {{ source('brut', 'sessions_contrats') }}
