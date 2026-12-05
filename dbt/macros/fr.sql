{# Nombre écrit à la française pour les phrases-réponses : virgule décimale, nombre fixe de
   décimales. Les phrases sont construites ici, jamais tapées dans le rapport : un chiffre ne
   vit qu'à un endroit. #}
{% macro fr(valeur, decimales=0) -%}
replace(printf('%.{{ decimales }}f', {{ valeur }}), '.', ',')
{%- endmacro %}
