{#
  Les deux feux binomiaux du rapport (méthode : powerbi/_brief/methode-feux.md). C'est la seule
  statistique calculée ici : intervalles, annonces de changement et décisions sont lus dans
  l'export du harness.

  Chaque macro rend une EXPRESSION SQL (pas une requête) : elle s'insère dans un SELECT, et ses
  arguments sont des colonnes ou des constantes. Le calcul somme les termes de la loi sur la
  liste des valeurs possibles : `range(a, b)` rend la liste [a, b[, `list_transform(…, lambda k:
  …)` calcule un terme par valeur, `list_sum` les additionne. Syntaxe `lambda k:` imposée par
  DuckDB 2.0 (la flèche `k ->` y est refusée).

  Chaque terme passe par les logarithmes : C(n, k) = exp(lgamma(n+1) − lgamma(k+1) −
  lgamma(n−k+1)) ne déborde pas pour n de l'ordre de quelques centaines. Précision vérifiée
  contre `math.comb` (tests/test_feux.py). Probabilités 0 et 1 traitées à part : ln(0) vaut −inf.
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
   perdrait les queues minuscules. #}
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

{# Feu contre un objectif, des deux côtés (premier passage) : trop bas, l'objectif n'est pas
   tenu ; trop haut, l'évaluateur ne trouve peut-être plus rien. Le rouge ne vient que du côté
   bas : un excès de réussite ne commande jamais une action immédiate. NULL sans effectif. #}
{% macro feu_bilateral(x, n, p, orange, rouge) -%}
(case
    when {{ n }} is null or {{ n }} = 0 then null
    when {{ binomiale_inf(x, n, p) }} < {{ rouge }} then 'rouge'
    when least({{ binomiale_inf(x, n, p) }}, {{ binomiale_sup(x, n, p) }}) < {{ orange }} then 'orange'
    else 'vert'
end)
{%- endmacro %}

{# Feu du seul côté bas (refus corrigés parmi les refus). NULL sans refus. #}
{% macro feu_inferieur(x, n, p, orange, rouge) -%}
(case
    when {{ n }} is null or {{ n }} = 0 then null
    when {{ binomiale_inf(x, n, p) }} < {{ rouge }} then 'rouge'
    when {{ binomiale_inf(x, n, p) }} < {{ orange }} then 'orange'
    else 'vert'
end)
{%- endmacro %}
