{#
  Nom de schéma = le +schema du dossier tel quel (staging, marts), au lieu du préfixe par défaut
  de dbt (main_staging) : une seule cible locale, le préfixe n'apporterait que du bruit.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
