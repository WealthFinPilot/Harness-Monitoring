{# Test générique : la table porte exactement une ligne (table de référence comme Maintenant). #}
{% test une_seule_ligne(model) %}
select count(*) as lignes from {{ model }} having count(*) <> 1
{% endtest %}
