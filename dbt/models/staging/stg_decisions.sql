-- Décisions proposées par le script (jamais décidées), dernier mois clos et mois en cours.
select mois, rang, regle, action, preuve, effet, controle
from {{ source('brut', 'decisions') }}
