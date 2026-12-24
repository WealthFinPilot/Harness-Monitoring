-- Un contrat de jalon par ligne, pseudonymisé (P03-C01). `projet` est le projet du contrat : il
-- fait foi pour le rattachement, pas le projet de la session qui a lancé l'évaluation.
-- `criteres` vide : page V3, contrat introuvable, ou contrat sans section de critères.
-- `defauts_echappes` vide : non suivi, jamais zéro.
select
    contrat,
    projet,
    ouvert,
    statut,
    modifications as modifications_approx,
    -- Jour UTC de clôture ; vide si le contrat n'est pas clos (ouvert, introuvable, autre).
    clos,
    -- Contrat qui a pris la suite après le renommage du dossier de projet ; null sinon.
    successeur,
    defauts_echappes,
    criteres
from {{ source('brut', 'contrats') }}
