-- Le coût sous-agents d'une session est la somme des coûts de ses sous-agents (usage_session.py
-- du harness). Lu dans le brut, en décimal exact : un écart signale un export incohérent, pas un
-- arrondi. Rend les sessions en écart ; le test passe quand il n'y en a aucune.
select s.session, s.cout_sous_agents, coalesce(sum(sa.cout), 0) as somme_sous_agents
from {{ source('brut', 'sessions') }} as s
left join {{ source('brut', 'sous_agents') }} as sa using (session)
group by s.session, s.cout_sous_agents
having s.cout_sous_agents <> coalesce(sum(sa.cout), 0)
