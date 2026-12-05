-- Une ligne par hook instrumenté (inventaire déclaré par le harness, version 3 de l'export).
-- `decisions` garde la forme de l'export (« bloque », ou plusieurs séparées par « | ») ; `actif`
-- passe de oui / non à un booléen. `journalise_depuis` ouvre la collecte du hook : avant cette
-- date, son absence d'événement n'est pas un zéro.
select
    hook,
    decisions,
    journalise_depuis,
    actif = 'oui' as actif
from {{ source('brut', 'hooks') }}
