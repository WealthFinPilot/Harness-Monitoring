-- Dépense de chaque semaine ISO close, depuis la première mesurée, répartie en trois postes qui
-- font le total : outillage (session de harness ou wiki), jalons de projet (part de la session
-- rattachée à des contrats, pages comprises), sans contrat (le reste). Une semaine sans session
-- vaut zéro. `usd_pages` : la part des jalons de projet qui vient des pages V3.
with parts as (
    select debut_semaine, 'outillage' as poste, usd_total as usd, false as page
    from {{ ref('fait_sessions') }}
    where est_outillage

    union all

    select l.debut_semaine, 'jalons', l.usd, c.est_page
    from {{ ref('int_liens') }} as l
    join {{ ref('fait_sessions') }} as s on s.session = l.session
    join {{ ref('fait_contrats') }} as c on c.contrat = l.contrat
    where not s.est_outillage

    union all

    select debut_semaine, 'sans', usd_total, false
    from {{ ref('fait_sessions') }}
    where not est_outillage and hors_jalon
),

semaines as (
    select cast(unnest(generate_series(
        cast(date_trunc('week', m.periode_debut) as date),
        cast(m.fenetre_fin - interval 6 day as date),
        interval 7 day)) as date) as debut_semaine
    from {{ ref('dim_maintenant') }} as m
),

postes (poste, poste_libelle, ordre_poste) as (
    values ('jalons', 'Jalons de projet', 1),
           ('outillage', 'Outillage (harness, wiki)', 2),
           ('sans', 'Sans contrat', 3)
),

grille as (
    select s.debut_semaine, p.poste, p.poste_libelle, p.ordre_poste,
           coalesce(sum(x.usd), 0) as usd,
           coalesce(sum(x.usd) filter (where x.page), 0) as usd_pages
    from semaines as s
    cross join postes as p
    left join parts as x on x.debut_semaine = s.debut_semaine and x.poste = p.poste
    group by all
)

select
    debut_semaine,
    strftime(debut_semaine, '%G-W%V') as semaine_iso,
    'S' || strftime(debut_semaine, '%V') as semaine_courte,
    poste,
    poste_libelle,
    ordre_poste,
    usd,
    usd_pages,
    -- Fenêtre de fonction : somme des semaines du même poste jusqu'à celle-ci.
    sum(usd) over (partition by poste order by debut_semaine) as usd_cumule,
    debut_semaine >= cast('{{ var("debut_vues") }}' as date) as dans_vues
from grille
order by debut_semaine, ordre_poste
