-- Tableau « Les échanges avec l'IA deviennent-ils plus lourds ? » en forme longue : une ligne par mesure et colonne
-- (mois clos, mois en cours, évolution annoncée par le script), pour une matrice dont les en-têtes viennent des
-- données. Les annonces de changement sont lues, jamais recalculées.
with mesures (mesure, libelle, explication, ordre) as (
    values ('prefixe', 'Texte lu au démarrage', 'règles et modes d''emploi chargés à la première requête', 1),
           ('contexte', 'Texte relu à chaque requête', 'la conversation entière, en moyenne', 2),
           ('cout_appel', 'Coût d''une requête', 'en moyenne', 3),
           ('effort_fort', 'Part de réflexion poussée', 'part du coût dépensée au-delà du réglage d''effort « high »', 4)
),

valeurs as (
    select
        m.mesure, m.libelle, m.explication, m.ordre, f.mois, f.mois_libelle, f.changement,
        case m.mesure
            when 'cout_appel' then {{ usd('f.valeur', 3) }}
            when 'effort_fort' then {{ pct('f.valeur') }}
            else coalesce({{ fr('f.valeur / 1000') }} || chr(160) || 'k' || chr(160) || 'jetons', '—')
        end as texte
    from mesures as m
    join {{ ref('fait_mois') }} as f on f.mesure = m.mesure
),

lignes as (
    select v.mesure, v.libelle, v.explication, v.ordre, 1 as ordre_colonne, v.mois_libelle as colonne, v.texte,
           false as changement
    from valeurs as v join {{ ref('dim_maintenant') }} as d on v.mois = d.mois_clos

    union all

    select v.mesure, v.libelle, v.explication, v.ordre, 2, v.mois_libelle, v.texte, false
    from valeurs as v join {{ ref('dim_maintenant') }} as d on v.mois = d.mois_courant

    union all

    select v.mesure, v.libelle, v.explication, v.ordre, 3, 'Évolution',
           case v.changement when true then 'changement' when false then 'rien de net' else '—' end,
           coalesce(v.changement, false)
    from valeurs as v join {{ ref('dim_maintenant') }} as d on v.mois = d.mois_courant
)

select * from lignes
order by ordre, ordre_colonne
