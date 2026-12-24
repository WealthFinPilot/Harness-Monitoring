{# Nombres et dates écrits à la française pour les phrases du rapport. Les phrases sont construites
   en SQL, jamais tapées dans le rapport : un chiffre ne vit qu'à un endroit. #}

{# Virgule décimale, milliers séparés par une espace fine insécable (U+202F). format('{:,.Nf}')
   écrit « 1,234.5 » ; on remplace d'abord la virgule des milliers, ensuite le point décimal. #}
{% macro fr(valeur, decimales=0) -%}
replace(replace(format('{' || ':,.{{ decimales }}f' || '}', cast({{ valeur }} as double)), ',', chr(8239)), '.', ',')
{%- endmacro %}

{# Montant en dollars (équivalent au tarif de l'API), « — » s'il est absent. #}
{% macro usd(valeur, decimales=0) -%}
coalesce({{ fr(valeur, decimales) }} || chr(160) || '$', '—')
{%- endmacro %}

{# Part (0 à 1) en pourcentage, « — » si elle est absente. #}
{% macro pct(valeur, decimales=0) -%}
coalesce({{ fr('100 * (' ~ valeur ~ ')', decimales) }} || chr(160) || '%', '—')
{%- endmacro %}

{# Nom français du mois d'une chaîne « AAAA-MM », en minuscules. #}
{% macro nom_mois(mois) -%}
(['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre',
  'novembre', 'décembre'])[cast(substr({{ mois }}, 6, 2) as integer)]
{%- endmacro %}

{# Première lettre en majuscule. #}
{% macro majuscule(texte) -%}
(upper(substr({{ texte }}, 1, 1)) || substr({{ texte }}, 2))
{%- endmacro %}

{# « 1 décision » / « 3 décisions » : le mot prend un s à partir de 2, sauf invariable (marque vide). #}
{% macro pluriel(n, mot, marque='s') -%}
({{ n }} || ' ' || '{{ mot }}' || case when {{ n }} > 1 then '{{ marque }}' else '' end)
{%- endmacro %}

{# Évolution d'un nombre face au mois précédent : « +19 % », « −8 % », « stable » ; NULL sans base. #}
{% macro evolution(valeur, avant) -%}
(case when {{ valeur }} is null or {{ avant }} is null or {{ avant }} = 0 then null
      when round(100 * ({{ valeur }} / {{ avant }} - 1)) = 0 then 'stable'
      else case when {{ valeur }} > {{ avant }} then '+' else '−' end
           || {{ fr('100 * abs(' ~ valeur ~ ' / ' ~ avant ~ ' - 1)') }} || chr(160) || '%' end)
{%- endmacro %}

{# Évolution d'une part, en points : l'écart entre deux pourcentages n'est pas un pourcentage. #}
{% macro evolution_points(valeur, avant) -%}
(case when {{ valeur }} is null or {{ avant }} is null then null
      when round(100 * ({{ valeur }} - {{ avant }})) = 0 then 'stable'
      else case when {{ valeur }} > {{ avant }} then '+' else '−' end
           || {{ fr('100 * abs(' ~ valeur ~ ' - ' ~ avant ~ ')') }} || chr(160) || 'point'
           || case when round(100 * abs({{ valeur }} - {{ avant }})) > 1 then 's' else '' end end)
{%- endmacro %}

{# Mention obligatoire sur toute page qui montre des montants. #}
{% macro mention_api() -%}
'Dollars' || chr(160) || ': équivalent au tarif de l''API, pas une facture.'
{%- endmacro %}
