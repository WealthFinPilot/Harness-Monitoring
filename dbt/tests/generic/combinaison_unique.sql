{#
  Test générique : aucune combinaison des colonnes données n'apparaît deux fois. Sert de clé
  composite aux tables filles (session + type, session + rôle + modèle…), sans dépendre du
  paquet dbt_utils (pas de `dbt deps`, donc pas d'accès réseau pour rejouer le pipeline).
#}
{% test combinaison_unique(model, colonnes) %}
select {{ colonnes | join(', ') }}, count(*) as occurrences
from {{ model }}
group by {{ colonnes | join(', ') }}
having count(*) > 1
{% endtest %}
