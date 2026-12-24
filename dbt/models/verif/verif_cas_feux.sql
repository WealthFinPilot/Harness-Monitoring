-- Cas de référence des feux (seed cas_feux) passés par les MÊMES macros que les marts. Le test
-- cas_feux_conformes compare le feu obtenu au feu attendu ; tests/test_feux.py compare les
-- probabilités à un calcul Python exact (math.comb). Table de vérification : jamais écrite en
-- Parquet, jamais lue par le rapport.
with constantes as (
    select
        max(case when cle = 'alerte_orange' then valeur end) as orange,
        max(case when cle = 'alerte_rouge' then valeur end) as rouge
    from {{ ref('reglage_feux') }}
)

select
    c.cas,
    c.sens,
    c.x,
    c.n,
    c.cible,
    {{ binomiale_inf('c.x', 'c.n', 'c.cible') }} as p_bas,
    {{ binomiale_sup('c.x', 'c.n', 'c.cible') }} as p_haut,
    case c.sens
        when 'bilateral' then {{ feu_bilateral('c.x', 'c.n', 'c.cible', 'k.orange', 'k.rouge') }}
        when 'inferieur' then {{ feu_inferieur('c.x', 'c.n', 'c.cible', 'k.orange', 'k.rouge') }}
    end as feu,
    c.feu_attendu
from {{ ref('cas_feux') }} as c
cross join constantes as k
order by c.cas
