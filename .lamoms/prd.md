# Migration du contrat de transactions vers NormalizedTransaction

```yaml
prd_id: monopoly-normalized-transaction-migration
project_id: monopoly
cycle_id: monopoly
journey_refs: []
status: accepted

# journey_refs est VIDE et ce n'est pas un oubli : aucune fiche de parcours
# n'existe pour gestio/monopoly dans la bibliotheque de connaissance au
# 2026-08-26. knowledge/profiles/gestio/ ne porte que PUBLIC.md et feedback/.
# A produire par Hermes Public ; a rattacher ici ensuite.

problem:
  statement: >
    monopoly extrait fidelement les transactions PDF mais les expose dans une forme
    interne : montant flottant, date en chaine, polarite separee, aucun identifiant de
    compte, aucun identifiant de ligne. gestio-core ne peut ni les stocker sans risque
    d arrondi, ni les dedoublonner contre l instantane enable-banking, ni savoir de quel
    compte elles proviennent. Sur les releves multi-comptes, les operations de plusieurs
    comptes sont aujourd hui melangees dans un seul lot.
  public: L utilisateur lui-meme, sur ses propres comptes personnels.
  actor: L utilisateur lance monopoly sur ses releves ; gestio-core consomme la sortie.
  expected_outcome: >
    Chaque releve PDF produit des transactions conformes a NormalizedTransaction,
    rattachees au bon compte, directement ingerables par gestio-core et rapprochables
    de l API enable-banking.

scope:
  included:
    - Contrat NormalizedTransaction et compute_fingerprint avec occurrence_index
    - Rattachement de chaque transaction a la section de compte dont elle provient
    - Declaration des sections de compte pour les 4 banques francaises du corpus
    - Extraction de external_reference, counterparty_iban, counterparty_name
    - Politique de bruit sur clean_description, mesuree par banque
    - Couche de normalisation Transaction -> NormalizedTransaction
    - Sortie JSON du contrat normalise, en remplacement du CSV
    - Validation empirique sur le corpus reel
  excluded:
    - >-
        Reconciliation PDF/API : appartient a gestio-core (decision de cadrage §4)
    - >-
        Calcul de solde, projection, categorisation semantique : frontiere OUT
    - >-
        Valorisation de portefeuille : absente des releves, hors de ce cycle
    - Modification des parseurs des 21 banques amont

decisions:
  - id: D1
    origin: docs/RESEARCH_TRANSACTION_CONTRACT.md ; DECISION_CADRAGE_CONTRACT.md §3.1
    decision: Montant de sortie en centiemes entiers signes uniquement. Aucun float expose.

  - id: D2
    origin: docs/RESEARCH_TRANSACTION_CONTRACT.md §3.2
    decision: booking_date est le pivot. Cote PDF, transaction_date reste None.
    rationale: >
      Piege de nommage a tenir : le groupe regex `transaction_date` des parseurs et le
      champ `Transaction.date` portent la date COMPTABLE. Les mapper sur
      NormalizedTransaction.transaction_date inverserait le pivot du solde previsionnel.

  - id: D3
    origin: DECISION_CADRAGE_CONTRACT.md §3.3
    decision: >
      RawTransaction et Transaction restent des representations internes de parsing.
      La normalisation est une couche additive au bord de sortie, pas une reecriture.
    rationale: >
      Verifie : les tests d integration des banques amont comparent des objets
      Transaction a des fixtures raw.csv / transformed.csv, jamais la sortie du
      pipeline. Une couche additive ne touche donc aucune banque amont.

  - id: D4
    origin: docs/AUDIT_CORPUS_PDF.md §3.1
    decision: occurrence_index entre dans compute_fingerprint.
    rationale: >
      Deux operations legitimement identiques le meme jour existent dans le corpus
      (deux trajets Velib le 25/06/2026, deux virements instantanes le 17/06/2025).

  - id: D5
    origin: Claude, mesure sur corpus reel, valide par djabi 2026-08-26
    decision: >
      Une transaction est rattachee a la section de compte dans laquelle elle est
      imprimee. Chaque banque declare ses sections et l identifiant de chacune.
      Une section non declaree n est pas parsee.
    rationale: >
      Constat sur le releve LBP de juillet 2025 : les operations du Livret A sont
      aujourd hui ingerees dans le lot du CCP. Le virement interne de 5,00 EUR du
      Livret A vers le CCP y apparait deux fois sous le meme compte. Le rattachement
      par section supprime ce double comptage sans rien perdre : les deux jambes
      subsistent, sur deux comptes distincts, reliees par l IBAN de contrepartie.

  - id: D6
    origin: Claude, mesure sur corpus reel, valide par djabi 2026-08-26
    decision: >
      raw_description conserve le libelle complet, espaces compactes.
      clean_description retire deux categories de jetons, et deux seulement :
      ceux extraits dans un champ dedie, et ceux constants ou redondants.
      La liste de bruit est etablie par mesure sur le corpus, banque par banque.
    rationale: >
      Le bruit est une donnee qu on ne sait pas exploiter. Mesure sur les 13 releves
      LBP : DATE DE VALEUR identique a la date d operation 64 fois sur 64 donc
      repetition pure ; CARTE NUMERO 486 constant sur ses 73 occurrences donc non
      discriminant ; DEFAULT seul sur 9 lignes ne designe rien. A l inverse
      REFERENCE (77), COMPTE FR76 (38) et les identifiants hexadecimaux de
      32 caracteres (13) sont exploitables et partent dans des champs dedies.
      Retirer du bruit n est pas irreversible : raw_description garde tout, et
      clean_description alimentant l empreinte, en retirer les jetons non
      discriminants la rend plus stable.

  - id: D7
    origin: Claude, corrige apres D8, valide par djabi 2026-08-26
    decision: >
      Transaction.balance devient float | None. None quand la banque n imprime pas
      de solde courant. Le zero reel est preserve.
    rationale: >
      Un premier arbitrage traitait le zero comme absent. Il devient faux des lors
      que le PEA Trade Republic est inclus : son solde revient reellement a 0,00 EUR
      apres chaque versement. Verifie que le changement est sans risque : show_balance
      n est jamais active dans le code ni dans les tests, et les fixtures des banques
      amont ne contiennent que date, description, amount.

  - id: D8
    origin: djabi 2026-08-26, sur preuve arithmetique du corpus
    decision: >
      Trade Republic declare deux sections de compte : le compte especes et le
      compte PEA. L apercu du fonds monetaire n est pas declare, donc pas parse.
    rationale: >
      Le PEA est un compte : Versement PEA fait bouger le solde especes
      (999,32 EUR -> 0,76 EUR le 29 janv. 2026), et le releve PEA enregistre la
      contrepartie. L ignorer perdrait la moitie de l ecriture.
      Le fonds monetaire n en est pas un : il achete 496,32 EUR le 21 janv. 2026 et
      revend le 30 janv., sans aucune ligne au releve especes et sans que le solde
      especes bouge (1496,32 EUR maintenu du 19 au 29 janv.). C est un placement
      interne de l argent deja compte dans le solde especes ; le parser produirait
      un double comptage.
      Le critere n est donc pas la presence d un IBAN mais : une section est un
      compte si ses mouvements font bouger un solde qui lui est propre.

  - id: D9
    origin: djabi 2026-08-26
    decision: La sortie devient JSON. Le CSV est supprime.
    rationale: >
      Le CSV aplatit SourceMetadata, efface la distinction None / chaine vide et
      retransforme les centiemes entiers en texte. Pydantic serialise le contrat en
      une ligne. Le changement retire du code au lieu d en ajouter.

  - id: D10
    origin: Claude 2026-08-26
    decision: >
      Le compte titre ordinaire Trade Republic n est pas une section et ne produit
      pas de transactions propres.
    rationale: >
      Verifie sur les deux PDF Trade Republic : aucune section titres, portefeuille
      ou valeur de marche. Les achats et ventes sont debites et credites directement
      du compte especes, avec ISIN et quantite dans le libelle. La ligne du compte
      especes est l enregistrement complet disponible.
      Plafond assume : monopoly donne la tresorerie, jamais la valorisation du
      portefeuille. Celle-ci exigerait une source de cours, absente des releves.

decision_gate:
  value: >
    Sans ce contrat, l historique long terme reste inexploitable par gestio-core :
    pas de Core Feature. C est le maillon bloquant de la courbe de solde previsionnel.
  time_to_value: Immediat pour les 4 banques du corpus des la sortie JSON normalisee.
  estimated_effort: 7 taches verticales, aucune reecriture des parseurs existants.
  impact: >
    Change la sortie publique de monopoly. N affecte pas l extraction PDF ni les tests
    d integration des banques amont, qui portent sur Transaction et non sur la sortie.
  risks:
    - account_id instable ou faux empoisonne l empreinte et casse le dedoublonnage aval.
    - Rupture du format de sortie pour un consommateur externe du fork.
    - >-
        Sections de compte mal bornees : perte ou fuite de transactions entre comptes.
  decision: continue
  rationale: >
    docs/DECISION_CADRAGE_CONTRACT.md §1 : contrat validé, frontieres respectees.
    Ce fichier n est pas a son emplacement contractuel : il devrait vivre dans
    .lamoms/decisions/. Signale a Hermes Project, non corrige ici.
  decided_by: Hermes Project, 2026-08-25

maquettes:
  user_flow_ref: null
  ui_ux_ref: null
  captures_ref: []
  visual_decisions:
    - monopoly est un fournisseur de donnees sans UI (AGENTS.md, scope.md, frontiere OUT).
      Aucune maquette d ecran n est produite ; la surface est le contrat de sortie.

experience_contract:
  user_flow:
    expected_behavior: >
      L utilisateur depose ses releves dans un dossier, lance une commande, obtient un
      fichier JSON par releve, pret pour gestio-core sans retouche.
    acceptance_criteria:
      - Une commande unique produit un JSON normalise par releve traite.
      - Relancer la commande sur le meme PDF reproduit exactement les memes valeurs d id.
  ux:
    expected_experience: >
      Aucune correction manuelle : debits negatifs, dates comptables, chaque operation
      rattachee au bon compte, doublons impossibles.
    acceptance_criteria:
      - L utilisateur retrouve une operation reelle qu il reconnait, au bon signe,
        a la bonne date et sur le bon compte.
      - Aucun releve du corpus ne produit d erreur de validation Pydantic.
  ui:
    expected_surface: >
      monopoly n a pas d ecran. Sa surface est le JSON normalise et l API Python publique.
    states:
      - Section de compte declaree -> transactions rattachees a son identifiant.
      - Aucune section declaree -> identifiant de repli au niveau du document,
        comportement des 21 banques amont, inchange.
      - Releve non reconnu -> erreur, aucun fichier ecrit, comportement actuel inchange.
    acceptance_criteria:
      - Les cles du JSON correspondent exactement aux champs de NormalizedTransaction.
      - Aucune valeur flottante en sortie.
  frontend:
    expected_behavior: >
      Reporte a gestio-core, qui n a aucun code au 2026-08-26. La preuve d usage visuelle
      d une extraction monopoly est la ligne correspondante dans la courbe de solde
      previsionnel ; elle ne peut pas etre constatee aujourd hui.
    acceptance_criteria: []
  backend:
    expected_behavior: >
      Le pipeline conserve extract et transform, et gagne une etape de normalisation qui
      produit des NormalizedTransaction a partir du statement et des Transaction
      transformees.
    rules:
      - Debit negatif, credit positif, en centiemes entiers.
      - booking_date = date de ligne apres resolution cross-year existante.
      - status toujours BOOKED cote PDF.
      - SourceMetadata renseigne pour chaque transaction.
      - reconciliation_id jamais rempli par monopoly.
      - Une transaction porte l identifiant de la section de compte ou elle est imprimee.
    acceptance_criteria:
      - Tout le corpus normalise sans erreur.
      - Fixtures raw.csv et transformed.csv des banques amont inchangees.

data_contract:
  inputs:
    - >-
        Releves PDF bancaires : LBP, Nickel, Sumeria, Trade Republic, et 21 banques amont.
  outputs:
    - list[NormalizedTransaction] via API Python.
    - Un fichier JSON par releve, tableau d objets NormalizedTransaction.
  transformations:
    - Transaction.amount (float) -> amount_cents (int signe) via Decimal(str(amount)) * 100
    - Transaction.date (str ISO) -> booking_date (date)
    - En-tete de section -> account_id porte par chaque transaction de la section
    - raw_description -> external_reference, counterparty_iban, counterparty_name
    - raw_description -> clean_description par retrait des jetons extraits et constants
    - (account_id, booking_date, amount_cents, jetons, occurrence_index) -> id
  persistence:
    - Aucune. monopoly ecrit des fichiers, ne stocke rien.

external_integrations:
  - >-
    enable-banking : aucun appel. monopoly garantit seulement les champs qui rendent le
    rapprochement possible cote gestio-core : external_reference, counterparty_iban,
    booking_date, amount_cents, id.

frontend_correlation:
  backend_calls: []
  data_transport:
    - JSON normalise sur disque, importe par gestio-core.
  ui_bindings:
    - >-
        deferred : gestio-core n a aucun code. Le binding cible est objet JSON -> point de
        la courbe de solde previsionnel.
  user_flow_transitions:
    - >-
        deferred : import gestio-core -> affichage de la courbe de solde previsionnel
        en moins de 10 secondes.

dependencies:
  - docs/DECISION_CADRAGE_CONTRACT.md
  - docs/RESEARCH_TRANSACTION_CONTRACT.md
  - docs/AUDIT_CORPUS_PDF.md
  - docs/RECONCILIATION_DECISION.md
  - >-
      Corpus PDF reel : /mnt/c/Users/djabi/Documents/relevé pdf

risks:
  - id: R1
    risk: account_id absent du code, aucune extraction existante a reutiliser.
    mitigation: T2 isolee en amont du normaliseur ; repli deterministe et avertissement.
  - id: R2
    risk: Rupture du format de sortie historique du fork.
    mitigation: Assumee. monopoly est ici un fournisseur gestio, pas une bibliotheque publique.
  - id: R3
    risk: Sections mal bornees, transactions perdues ou attribuees au mauvais compte.
    mitigation: T7 compare le comptage par compte au releve papier, section par section.
  - id: R4
    risk: >
      La politique de bruit de D6 est mesuree sur LBP. Une liste devinee pour une autre
      banque retirerait une donnee exploitable.
    mitigation: T4 exige la mesure sur corpus avant ecriture de chaque liste.

human_validation:
  required_questions:
    - D6, politique de bruit sur clean_description.
    - D7, Transaction.balance nullable.
    - D8, inclusion du PEA et exclusion du fonds monetaire Trade Republic.
    - D9, sortie JSON en remplacement du CSV.
  expected_verdict: accept
  verdict: accept
  validated_by: djabi, 2026-08-26

agent_handoffs:
  - from: hermes_project
    to: claude
    date: 2026-08-26
  - from: claude
    to: copilot
    date: 2026-08-26
```

## Graphe de taches

```
T1 ─┐
T2 ─▶ T3 ─┼─▶ T5 ─▶ T6 ─▶ T7
T4 ───────┘
```

Ordre d execution : T1, T2, T3, T4, T5, T6, T7. Une seule tache a la fois.

| # | Titre | Depend de |
|---|---|---|
| T1 | Le contrat NormalizedTransaction existe | aucune |
| T2 | Une transaction sait de quelle section de compte elle vient | aucune |
| T3 | Les 4 banques francaises declarent leurs sections | T2 |
| T4 | Reference, IBAN et libelle propre sortent du libelle brut | aucune |
| T5 | Un releve produit des transactions normalisees | T1, T3, T4 |
| T6 | La sortie est du JSON normalise | T5 |
| T7 | Le contrat tient sur le corpus reel | T3, T5, T6 |

### Le contrat de chaque tâche

T1 est faite — commit `fbd869b`, branche `T1-contract-normalized-transaction`.
Les six suivantes portent chacune trois blocs, et ils se transcrivent tels quels
dans le corps de leur issue. « Critères d'acceptation » se démontre par une
machine ; « Vérification réelle » se constate par un humain.

---

#### T2 — Une transaction sait de quelle section de compte elle vient

Décision D5, mesurée sur le relevé LBP de juillet 2025 : les opérations du Livret A
sont aujourd'hui ingérées dans le lot du CCP, et le virement interne de 5,00 € du
Livret A vers le CCP **y apparaît deux fois sous le même compte**.

Le rattachement par section supprime ce double comptage sans rien perdre : les deux
jambes subsistent, sur deux comptes distincts, reliées par l'IBAN de contrepartie.

**Critères d'acceptation**
- [ ] chaque transaction porte l'identifiant de la section où elle est imprimée
- [ ] une section non déclarée n'est pas parsée
- [ ] sur le relevé LBP de juillet 2025, le virement de 5,00 € n'apparaît plus deux fois sous le même compte
- [ ] les deux jambes subsistent, sur deux comptes distincts

**Vérification réelle**
- Scénario : relire le relevé LBP de juillet 2025 après extraction.
- Résultat visible attendu : le virement interne apparaît une fois sur chaque compte, et l'utilisateur reconnaît les deux jambes.
- Preuve : la sortie, comparée au relevé papier.

---

#### T3 — Les quatre banques françaises déclarent leurs sections

Décision D8, sur preuve arithmétique du corpus. **Le critère n'est pas la présence
d'un IBAN : une section est un compte si ses mouvements font bouger un solde qui
lui est propre.**

Trade Republic déclare deux sections — le compte espèces et le PEA. Le PEA est un
compte : un versement fait bouger le solde espèces, de 999,32 € à 0,76 € le
29 janvier 2026. L'aperçu du fonds monétaire n'en est pas un : il achète 496,32 €
le 21 janvier et revend le 30, **sans aucune ligne au relevé espèces et sans que le
solde bouge**. Le déclarer produirait un double comptage. Le compte titre ordinaire
non plus, décision D10.

**Critères d'acceptation**
- [ ] chaque section déclarée a un solde propre que ses mouvements font bouger
- [ ] l'aperçu du fonds monétaire de Trade Republic n'est pas déclaré
- [ ] le compte titre ordinaire n'est pas déclaré
- [ ] aucune section n'est déclarée sur le seul motif qu'un IBAN est présent

**Vérification réelle**
- Scénario : extraire le relevé Trade Republic de janvier 2026.
- Résultat visible attendu : deux comptes, espèces et PEA. Le fonds monétaire n'apparaît nulle part, et le total espèces correspond au relevé papier.
- Preuve : la sortie et le relevé, côte à côte.

---

#### T4 — Référence, IBAN et libellé propre sortent du libellé brut

Décision D6 : **la liste de bruit est établie par mesure, banque par banque.** Sur
les 13 relevés LBP, DATE DE VALEUR est identique à la date d'opération 64 fois sur
64, REFERENCE apparaît 77 fois, COMPTE FR76 38 fois. Une liste devinée pour une
autre banque retirerait une donnée exploitable.

**Deux IBAN distincts, à ne pas confondre** — c'est le piège de cette tâche :

```
counterparty_iban   l'IBAN de la CONTREPARTIE, extrait du libellé.
                    Il relie les deux jambes d'un virement interne (D5).

l'IBAN du compte    extrait de l'EN-TÊTE DE PAGE 1, présent dans 27 relevés
                    sur 27. C'est lui que DEC-004 utilise pour résoudre
                    l'identité du compte. Il ne va pas dans counterparty_iban.
```

**Critères d'acceptation**
- [ ] la liste de bruit de chaque banque est mesurée sur son corpus avant d'être écrite, et la mesure est consignée
- [ ] `raw_description` conserve tout ; `clean_description` en dérive
- [ ] `counterparty_iban` ne porte jamais l'IBAN du compte lui-même
- [ ] l'IBAN du compte est extrait de l'en-tête de page 1 et transmis
- [ ] retirer du bruit reste réversible : rien n'est perdu

**Vérification réelle**
- Scénario : comparer `raw_description` et `clean_description` sur vingt lignes réelles, dont un virement interne.
- Résultat visible attendu : le libellé propre reste compréhensible, et l'IBAN de contrepartie du virement est celui de l'autre compte, pas celui du relevé.
- Preuve : les vingt lignes, relues.

---

#### T5 — Un relevé produit des transactions normalisées

Décisions D1, D2, D3 et D7. La normalisation est une **couche additive au bord de
sortie**, pas une réécriture : `RawTransaction` et `Transaction` restent les
représentations internes de parsing, et les fixtures des banques amont ne bougent
pas.

**Le piège de nommage de D2, à tenir** : le groupe regex `transaction_date` des
parseurs et le champ `Transaction.date` portent la date **comptable**. Les mapper
sur `NormalizedTransaction.transaction_date` inverserait le pivot du solde
prévisionnel.

**Un arbitrage a été levé le 2026-08-30, et il vaut d'être connu.** On a cru un
moment que D11 et DEC-004 se contredisaient sur le lieu de calcul de l'empreinte.
Ce n'était pas le cas : l'empreinte identifie une ligne **dans sa source**, et le
rapprochement PDF/API se fait par **appariement à trois niveaux**, pas par égalité
d'empreintes. Le niveau 1 tolère un jour d'écart de date, ce qu'une égalité de
hash ne permettrait jamais.

`compute_fingerprint` reste donc local à monopoly, conformément à D11. Ce que
monopoly transmet dans `account_id`, c'est **l'identifiant du compte tel qu'il est
imprimé** — l'IBAN de l'en-tête quand il y en a un. gestio-core le résout vers son
identifiant interne au moment d'ingérer, et c'est cette valeur résolue que
l'appariement compare.

**Critères d'acceptation**
- [ ] montants en centimes entiers signés ; aucun flottant exposé
- [ ] `booking_date` porte la date comptable ; côté PDF `transaction_date` reste `None`
- [ ] une balance absente reste `None`, **jamais 0** — le zéro est une valeur, l'absence n'en est pas une
- [ ] les fixtures `raw.csv` et `transformed.csv` des banques amont sont inchangées
- [ ] tout le corpus se normalise sans erreur de validation Pydantic

**Vérification réelle**
- Scénario : normaliser un relevé et comparer une opération connue à sa ligne papier.
- Résultat visible attendu : le bon signe, la bonne date, le bon compte.
- Preuve : la ligne et son relevé.

---

#### T6 — La sortie est du JSON normalisé

Décision D9 : **le CSV aplatit `SourceMetadata` et efface la distinction entre
`None` et la chaîne vide.** Cette distinction n'est pas cosmétique — c'est elle qui
permet à gestio-core de savoir qu'un solde est absent plutôt que nul, et donc de
déclarer un mois invérifiable au lieu de le déclarer incomplet.

**Critères d'acceptation**
- [ ] un fichier JSON par relevé, tableau d'objets `NormalizedTransaction`
- [ ] `SourceMetadata` est préservé et non aplati
- [ ] `None` reste distinct de la chaîne vide dans la sortie
- [ ] aucune valeur flottante
- [ ] les clés du JSON correspondent exactement aux champs du contrat

**Vérification réelle**
- Scénario : produire le JSON d'un relevé portant une opération sans solde imprimé.
- Résultat visible attendu : le champ de solde est `null`, pas `0` ni `""`.
- Preuve : le JSON produit.

---

#### T7 — Le contrat tient sur le corpus réel

La tâche qui autorise gestio-core à consommer la sortie.

**Une mesure y est due, et gestio-core l'attend** : le taux de renseignement de
`balance_after_cents` sur le corpus. La vérification de complétude d'un mois, côté
gestio-core, repose sur la chaîne des soldes. Si le champ est presque toujours
absent, tous les mois deviennent invérifiables et plus rien ne se calcule — et
personne ne le saura tant que la mesure n'est pas faite.

**Critères d'acceptation**
- [ ] les 27 relevés du corpus se normalisent sans erreur de validation
- [ ] le taux de renseignement de `balance_after_cents` est mesuré, par banque, et consigné
- [ ] le comptage des opérations par compte correspond au relevé papier, section par section
- [ ] aucune opération n'est perdue ni attribuée au mauvais compte

**Vérification réelle**
- Scénario : comparer, sur trois relevés de banques différentes, le nombre d'opérations par compte à celui du relevé papier.
- Résultat visible attendu : les comptes coïncident, section par section.
- Preuve : les trois comparaisons ; si elles n'ont pas été faites, l'indiquer comme non vérifiées.
