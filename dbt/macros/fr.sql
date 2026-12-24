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

{# Mois abrégé : « déc. ». #}
{% macro mois_court(mois) -%}
(['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.',
  'déc.'])[cast(substr({{ mois }}, 6, 2) as integer)]
{%- endmacro %}

{# Mention obligatoire sur toute page qui montre des montants. #}
{% macro mention_api() -%}
'Dollars' || chr(160) || ': équivalent au tarif de l''API, pas une facture.'
{%- endmacro %}

{# Vocabulaire du rapport posé sur une phrase écrite par l'export (« jalon » y devient « livrable »).
   Le texte brut reste dans sa colonne ; seuls des mots changent, jamais un nombre. #}
{% macro vocabulaire(texte) -%}
{%- set mots = [('jalons acceptés', 'livrables validés'), ('jalon', 'livrable'),
                ('journaliser au lieu de demander', 'noter sans demander'),
                ('préfixe en baisse', 'conversations plus légères au démarrage'),
                ('un incident la rétablit', 'un incident rétablit la demande'),
                ('skill(s) (user-invocable-only)', "modes d''emploi inutilisés"),
                ('disponibles en /', 'disponibles à la demande')] -%}
{%- set ns = namespace(sql=texte) -%}
{%- for avant, apres in mots -%}
{%- set ns.sql = 'replace(' ~ ns.sql ~ ", '" ~ avant ~ "', '" ~ apres ~ "')" -%}
{%- endfor -%}
{{ ns.sql }}
{%- endmacro %}
