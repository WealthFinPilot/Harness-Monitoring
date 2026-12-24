-- La page du harness recalculée mois par mois, une ligne par mois et mesure. Onze mesures sont
-- recalculées ici, depuis les mêmes définitions que decider.py, et recoupées avec revues.csv par
-- outils/recoupement_revue.py ; deux sont lues (premier_passage, decisions_en_attente), comme les
-- intervalles et les annonces de changement : ce projet ne refait pas la statistique.
--
-- Mois d'une session : celui de son jour ; mois d'un jalon : celui de sa clôture.
with mois as (
    select distinct mois from {{ ref('fait_sessions') }}
),

premier_jour as (
    select min(jour) as jour from {{ ref('fait_sessions') }}
),

-- ── Mesures de sessions ─────────────────────────────────────────────────────────────────────
-- filter (where …) restreint l'agrégat à certaines lignes, sans CASE ; coalesce : une somme sur
-- aucune ligne vaut NULL, ici un vrai zéro.
sessions as (
    select
        mois,
        count(*) as n,
        sum(usd_total) as total,
        sum(usd_principal) as principal,
        sum(appels_conduite) as appels,
        count(*) filter (where appels_conduite > 0) as actives,
        sum(coalesce(prefixe, 0)) as prefixe,
        sum(contexte_somme) as contexte,
        sum(usd_effort_fort) as fort,
        coalesce(sum(usd_total) filter (where hors_jalon), 0) as hors,
        coalesce(sum(usd_total) filter (where est_outillage), 0) as outillage
    from {{ ref('fait_sessions') }}
    group by mois
),

-- ── Indice : coût par critère accepté ───────────────────────────────────────────────────────
par_critere as (
    select c.mois_clos as mois, c.usd_par_critere as x
    from {{ ref('fait_contrats') }} as c
    cross join premier_jour as j
    where c.statut = 'accepté' and c.usd_par_critere is not null and c.usd_reparti > 0
      and c.ouvert >= j.jour
),

indice as (
    select
        m.mois,
        count(p.x) as n,
        case when count(p.x) >= r.jalons_indice_minimum then median(p.x) end as valeur
    from mois as m
    cross join {{ ref('dim_regles') }} as r
    left join par_critere as p on p.mois = m.mois
    group by m.mois, r.jalons_indice_minimum
),

indice_avant as (
    select m.mois, count(p.x) as n, median(p.x) as valeur
    from mois as m
    left join par_critere as p on p.mois < m.mois
    group by m.mois
),

-- ── Jalons clos dans le mois (pages exclues) ────────────────────────────────────────────────
clos as (
    select
        m.mois,
        count(c.contrat) as n,
        coalesce(sum(c.defauts_echappes), 0) as defauts,
        count(c.interventions_reparties) as n_gestes,
        median(c.interventions_reparties) as interventions
    from mois as m
    left join {{ ref('fait_contrats') }} as c
        on c.mois_clos = m.mois and c.statut = 'accepté' and not c.est_page
    group by m.mois
),

calcule as (
    select mois, 'total' as mesure, total as valeur, n as effectif from sessions
    union all
    -- nullif : un dénominateur nul rend NULL (non mesurable), jamais une division en erreur.
    select mois, 'prefixe', prefixe / nullif(actives, 0), n from sessions
    union all
    select mois, 'contexte', contexte / nullif(appels, 0), n from sessions
    union all
    select mois, 'cout_appel', principal / nullif(appels, 0), n from sessions
    union all
    select mois, 'effort_fort', fort / nullif(principal, 0), n from sessions
    union all
    select mois, 'hors_jalon', hors / nullif(total, 0), n from sessions
    union all
    select mois, 'outillage', outillage / nullif(total, 0), n from sessions
    union all
    select mois, 'indice', valeur, n from indice
    union all
    select mois, 'indice_avant', valeur, n from indice_avant
    union all
    select mois, 'defauts_echappes', defauts, n from clos
    union all
    select mois, 'interventions', interventions, n_gestes from clos
)

select
    r.mois,
    {{ majuscule(nom_mois('r.mois')) }} as mois_nom,
    {{ majuscule(nom_mois('r.mois')) }} || case when r.partiel then ' (partiel)' else '' end as mois_libelle,
    r.partiel,
    r.mesure,
    case when r.mesure in ('premier_passage', 'decisions_en_attente') then r.valeur
         else c.valeur end as valeur,
    case when r.mesure in ('premier_passage', 'decisions_en_attente') then r.effectif
         else c.effectif end as effectif,
    r.bas,
    r.haut,
    r.changement
from {{ ref('stg_revues') }} as r
left join calcule as c on c.mois = r.mois and c.mesure = r.mesure
order by r.mois, r.mesure
