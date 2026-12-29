# Données

Source, anonymisation, règles de lecture et règles d'ingestion. Retour au [README](../README.md).

## Source

Le seul fichier d'entrée est un export que le harness produit lui-même, en **variante publique** :
le projet ne lit jamais les journaux ni les transcripts de Claude Code. Le schéma (version 5) est
le contrat de données ; l'ingestion refuse tout export dont `export.json` porte une autre version
ou une autre variante.

| Fichier | Grain | Contenu |
|---|---|---|
| `sessions.csv` | session | projet, jour, durée, prompts, appels d'API, jetons, dollars (fil principal, sous-agents, appels internes), temps actif, nature, interventions, contexte et préfixe |
| `sessions_contrats.csv` | session × contrat | part de la session rattachée au contrat |
| `sous_agents.csv` | session × type | lancements, relances, appels, jetons, dollars |
| `modeles.csv` | session × rôle × modèle | appels, jetons, dollars |
| `efforts.csv` | session × effort | dollars du fil principal par niveau d'effort |
| `outils.csv`, `skills.csv` | session × outil ou skill | appels (outils MCP regroupés par serveur) |
| `contrats.csv` | contrat de jalon | projet, ouverture, clôture, statut, nombre de critères, modifications, successeur après renommage, défauts échappés |
| `evaluations.csv`, `verdicts.csv` | passage ; session × verdict | verdicts de l'évaluateur, rang du passage dans le contrat |
| `barrieres.csv`, `hooks.csv` | déclenchement ; hook | décision, catégorie, réponse à une demande ; inventaire et début de journalisation |
| `revues.csv` | mois × mesure | valeur, intervalle, effectif, mois partiel ou non, changement annoncé |
| `decisions.csv` | mois × rang | règle, action proposée, preuve, effet attendu, date de contrôle |
| `changements.csv` | objet du harness changé | jour du commit, nature, décision liée |
| `connaissances.csv` | jour × type | pages créées dans la base de connaissances |
| `export.json` | export | version et variante du schéma, date, effectifs, seuils des règles |

## Ce qui a été retiré avant publication

- **Projets pseudonymisés** : `harness` désigne le dépôt de configuration lui-même, `wiki` la base de
  connaissances ; ce sont l'outillage. Les autres sont `P01`, `P02`… La table de correspondance reste privée.
- **Sessions** identifiées par les 12 premiers caractères d'un SHA-256.
- **Contrats pseudonymisés** (`P03-C01` : projet, puis rang) : le nom de fichier d'un contrat,
  qui décrit le travail, n'est jamais publié.
- **Temps au jour UTC** : aucune heure n'est publiée, l'horodatage exact dessinerait le rythme
  de travail.
- **Retirés** : répertoires de travail, motifs des barrières (chemins de fichiers, publiés
  seulement traduits en catégorie fermée), toute valeur détectée par un hook.

## Unités et règles de lecture

- **Dollars** : jetons valorisés au tarif public de l'API, modèle par modèle. C'est un **équivalent au tarif
  de l'API, pas une facture** : il sert à comparer, dans le temps et entre projets.
- **Rien n'est mesuré avant le 2026-10-17** (purge des transcripts à 120 jours) : une semaine
  absente n'est pas un coût nul, et le calendrier commence à cette date.
- **Mois en cours** : la Synthèse porte sur lui et le compare au mois précédent, entier. La date d'arrêt des
  données, en haut de chaque page, dit où il s'arrête.
- **Coût d'un jalon** : chaque session est répartie entre les contrats qu'elle a fait avancer
  (`sessions_contrats.csv`) ; le reste est « sans contrat ». Le coût par critère divise celui d'un jalon
  accepté par le nombre de critères de son contrat.
- **Pages V3 du site** : comptées comme jalons dans les volumes, les coûts et le coût médian par jalon, à la
  demande de l'auteur. Elles restent hors de la validation et du coût par critère : sans contrat, elles n'ont
  ni critère ni passage d'évaluateur.
- **Ordre des passages** : le rang `passage` est calculé par l'exporteur sur l'horodatage exact,
  avant l'arrondi au jour ; c'est la seule source de l'ordre, plusieurs passages d'un contrat
  tombant souvent le même jour. Le projet d'un passage est celui de son contrat, jamais celui de
  la session qui l'a lancé.
- **Statuts de contrat** : `introuvable` = contrat évalué dont le fichier n'existe plus, compté et
  jamais filtré ; `modifications` est un compte approximatif.
- **Tout taux est affiché avec son effectif**.
- Une donnée absente est un champ vide, lu comme NULL, jamais comme zéro.
- **Validation** : part des livrables vérifiés que l'évaluateur accepte, du premier coup ou après correction,
  sans arbitrage de l'auteur ; objectif 75 %. Les livrables clos sans vérification sont hors du calcul. Min et max sont les limites entre lesquelles le taux varie normalement autour de l'objectif,
  à cet effectif (loi binomiale exacte).
- **Barrières** : chaque hook n'est mesuré qu'à partir de son début de journalisation (le 2026-11-26 au plus
  tôt). La catégorie dit quelle règle a déclenché, pas si le déclenchement était fondé. Une demande toujours
  acceptée n'est pas forcément inutile.

## Volumétrie (export du 2026-12-26)

290 sessions de 20 projets, du 2026-10-17 au 2026-12-26 ; 2 007 $ au tarif de l'API, dont
7,2 % pour les sous-agents. 101 contrats de jalon, dont 64 évalués en 91 passages ; 367 déclenchements de
6 hooks.

## Règles d'ingestion

- Clé `session` : une session déjà en base est **remplacée avec toutes ses lignes filles**, dans
  une seule transaction ; rejouer le même export ne change rien.
- `barrieres` est remplacée par sa clé `evenement` (hachage de l'horodatage exact, du hook, de
  la session et du rang, stable d'un export à l'autre) ; `hooks` par sa clé `hook`. Un événement
  ou un hook absent d'un export plus récent est conservé et signalé. Une barrière dont la session
  manque à `sessions.csv` (session en cours au moment de l'export) est chargée et signalée.
- `revues` et `decisions` sont remplacées en bloc : l'exporteur les recalcule en entier à chaque fois.
- `evaluations` suit la règle de sa session ; `contrats` est remplacé par sa clé `contrat`. Un
  contrat absent d'un export plus récent est conservé et signalé. Les passages d'une session
  disparue sont conservés sans rang : l'exporteur a renuméroté leur contrat sans eux.
- Une session présente en base mais absente d'un export plus récent est **conservée et
  signalée**, jamais supprimée en silence : le journal amont est cumulatif, sa disparition est un
  défaut à remonter.
- Un export incohérent (effectifs différents de `export.json`, session ou contrat en double,
  ligne fille orpheline, évaluation d'un contrat inconnu, rang de passage en double, événement de
  barrière vide ou en double, barrière d'un hook non inventorié, en-tête inattendu) est refusé
  avant toute écriture.
