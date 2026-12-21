-- Une ligne par contrat de jalon, pseudonymisé (P03-C01). `projet` est le projet du contrat : il
-- fait foi pour le rattachement, pas le projet de la session qui a lancé l'évaluation.
-- `modifications` est un compte approximatif des puces de la section « Modifications du
-- contrat » (sa forme varie d'un projet à l'autre) : le nom de colonne le rappelle à l'écran.
select
    contrat,
    projet,
    ouvert,
    statut,
    modifications as modifications_approx,
    -- Jour UTC de clôture ; vide si le contrat n'est pas clos (ouvert, introuvable, autre).
    clos,
    -- Contrat qui a pris la suite après le renommage du dossier de projet ; null sinon.
    successeur
from {{ source('brut', 'contrats') }}
