-- Une ligne par session et effort du fil principal ; leur somme est le montant du fil principal.
select session, effort, usd
from {{ source('brut', 'efforts') }}
