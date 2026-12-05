{#
  Lois exactes des feux de synthèse (méthode : powerbi/_brief/methode-feux.md).

  Chaque macro rend une EXPRESSION SQL (pas une requête) : elle s'insère dans un SELECT, et ses
  arguments sont des colonnes ou des constantes. Le calcul somme les termes de la loi sur la
  liste des valeurs possibles : `range(a, b)` rend la liste [a, b[, `list_transform(…, lambda k:
  …)` calcule un terme par valeur, `list_sum` les additionne. Syntaxe `lambda k:` imposée par
  DuckDB 2.0 (la flèche `k ->` y est refusée).

  Chaque terme passe par les logarithmes : C(n, k) = exp(lgamma(n+1) − lgamma(k+1) −
  lgamma(n−k+1)) ne déborde pas pour n de l'ordre de quelques centaines, là où la factorielle
  exacte déborderait d'un double. Précision vérifiée contre `math.comb` (tests/test_feux.py).

  Bornes de `range` converties en entiers : un effectif lu en décimal (seed mêlant cas entiers
  et ratios) y serait refusé.

  Cibles 0 et 1 traitées à part : ln(0) vaut −inf dans DuckDB, et 0 × ln(0) n'est pas un nombre.
#}

{# P(X ≤ x) pour X ~ Binomiale(n, p). #}
{% macro binomiale_inf(x, n, p) -%}
(case
    when {{ x }} < 0 then 0.0
    when {{ x }} >= {{ n }} then 1.0
    when {{ p }} <= 0 then 1.0
    when {{ p }} >= 1 then 0.0
    else list_sum(list_transform(range(0, cast({{ x }} as bigint) + 1), lambda k:
        exp(lgamma({{ n }} + 1) - lgamma(k + 1) - lgamma({{ n }} - k + 1)
            + k * ln({{ p }}) + ({{ n }} - k) * ln(1 - {{ p }}))))
end)
{%- endmacro %}

{# P(X ≥ x) pour X ~ Binomiale(n, p), sommée directement sur [x, n] : un « 1 − P(X ≤ x−1) »
   perdrait les queues minuscules (200 sur 200 à 75 % : environ 1e−25). #}
{% macro binomiale_sup(x, n, p) -%}
(case
    when {{ x }} <= 0 then 1.0
    when {{ x }} > {{ n }} then 0.0
    when {{ p }} <= 0 then 0.0
    when {{ p }} >= 1 then 1.0
    else list_sum(list_transform(range(cast({{ x }} as bigint), cast({{ n }} as bigint) + 1), lambda k:
        exp(lgamma({{ n }} + 1) - lgamma(k + 1) - lgamma({{ n }} - k + 1)
            + k * ln({{ p }}) + ({{ n }} - k) * ln(1 - {{ p }}))))
end)
{%- endmacro %}

{# P(X ≥ x) pour X ~ Poisson(mu), par complément de la somme sur [0, x[. La précision absolue
   (≈ 1e−15) suffit : les limites du feu sont 2,5 % et 0,15 %. #}
{% macro poisson_sup(x, mu) -%}
(case
    when {{ x }} <= 0 then 1.0
    when {{ mu }} <= 0 then 0.0
    else greatest(0.0, 1 - list_sum(list_transform(range(0, cast({{ x }} as bigint)), lambda k:
        exp(-{{ mu }} + k * ln({{ mu }}) - lgamma(k + 1)))))
end)
{%- endmacro %}

{# Feu d'une probabilité, contre les deux constantes de méthode lues dans le réglage. #}
{% macro feu_probabilite(probabilite, orange, rouge) -%}
(case
    when {{ probabilite }} < {{ rouge }} then 'rouge'
    when {{ probabilite }} < {{ orange }} then 'orange'
    else 'vert'
end)
{%- endmacro %}

{# Feu d'un rapport à une référence mobile, avec la tolérance t comme seul poids. #}
{% macro feu_ratio(valeur, reference, tolerance) -%}
(case
    when {{ reference }} is null or {{ reference }} <= 0 then 'gris'
    when {{ valeur }} <= {{ reference }} * (1 + {{ tolerance }}) then 'vert'
    when {{ valeur }} <= {{ reference }} * (1 + 2 * {{ tolerance }}) then 'orange'
    else 'rouge'
end)
{%- endmacro %}

{# Rang de gravité d'un feu, pour retenir le pire de deux tests. #}
{% macro rang_feu(feu) -%}
(case {{ feu }} when 'rouge' then 3 when 'orange' then 2 when 'vert' then 1 else 0 end)
{%- endmacro %}
