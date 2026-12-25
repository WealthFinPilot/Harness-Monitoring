-- Un contrat par ligne : coût et gestes répartis depuis les sessions, issue du contrôle, et ce que
-- le contrat est (page V3, jalon de projet).
--
-- Page V3 : contrat accepté sans critère, sans fichier de contrat (`modifications` vide), sans
-- passage d'évaluateur et sans suivi de défauts. Un contrat introuvable a aussi `criteres` vide, et
-- un contrat rédigé peut n'avoir ni critère ni évaluateur : ni l'un ni l'autre n'est une page.
-- Une page compte dans les volumes, les coûts, la trajectoire et le coût par jalon, jamais dans
-- l'indice ni la validation : elle n'a ni critère ni passage d'évaluateur.
with liens as (
    select contrat, sum(usd) as usd_reparti, sum(interventions) as interventions_reparties
    from {{ ref('int_liens') }}
    group by contrat
),

-- Passages du contrat, ancien nom compris, dans l'ordre : ancien nom, puis jour, puis rang.
-- first(… order by …) rend le premier selon ce tri, last(…) le dernier.
passages as (
    select
        contrat,
        count(*) as nb_passages,
        first(verdict order by nom_actuel, jour, passage) as verdict_premier,
        last(verdict order by nom_actuel, jour, passage) as verdict_dernier
    from {{ ref('int_passages') }}
    group by contrat
),

contrats as (
    select
        c.*,
        p.projet_actuel,
        p.est_outillage,
        coalesce(e.nb_passages, 0) as nb_passages,
        e.verdict_premier,
        e.verdict_dernier,
        l.usd_reparti,
        l.interventions_reparties,
        coalesce(c.statut = 'accepté' and c.criteres is null and c.modifications_approx is null
                 and e.contrat is null and c.defauts_echappes is null, false) as est_page
    from {{ ref('stg_contrats') }} as c
    join {{ ref('dim_projet') }} as p on p.projet = c.projet
    left join liens as l on l.contrat = c.contrat
    left join passages as e on e.contrat = c.contrat
)

select
    c.contrat,
    c.projet,
    c.projet_actuel,
    c.est_outillage,
    c.ouvert,
    c.statut,
    -- Statut écrit dans le rapport, dans le vocabulaire des livrables.
    case c.statut when 'accepté' then 'validé' when 'ouvert' then 'en cours' else c.statut end as statut_libelle,
    c.clos,
    strftime(c.clos, '%Y-%m') as mois_clos,
    strftime(c.clos, '%G-W%V') as semaine_clos,
    c.criteres,
    c.defauts_echappes,
    c.successeur,
    c.est_page,
    -- Jalon de projet : accepté, hors outillage (sous son nom actuel). Pages comprises.
    c.statut = 'accepté' and not c.est_outillage as est_jalon_projet,
    c.nb_passages,
    c.usd_reparti,
    c.interventions_reparties,
    case when c.criteres > 0 then c.usd_reparti / c.criteres end as usd_par_critere,
    -- Coût mesuré en entier : un contrat ouvert avant le premier jour mesuré a un coût tronqué
    -- (une page n'a pas ce risque : toutes sont postérieures).
    c.usd_reparti is not null and (c.est_page or c.ouvert >= m.periode_debut) as cout_complet,
    case
        when c.statut <> 'accepté' or c.est_page then null
        when c.verdict_premier is null then 'sans_evaluateur'
        when c.verdict_premier = 'ACCEPTÉ' then 'premier_coup'
        when c.verdict_dernier = 'ACCEPTÉ' then 'apres_correction'
        else 'tranche'
    end as issue
from contrats as c
cross join {{ ref('dim_maintenant') }} as m
order by c.contrat
