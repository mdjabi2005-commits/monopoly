# Décision de Cadrage : Contrat Pydantic commun PDF / API
> Rôle : Hermès Project
> Projet : monopoly / gestio-core / enable-banking
> Date : 25 août 2026
> Statut : Validé

## 1. Verdict global
La proposition de contrat commun est **validée**. Elle devient le **contrat de référence inter-projets** pour la normalisation des transactions bancaires. Elle respecte les frontières du projet `monopoly`, le périmètre mono-utilisateur, et la Core Feature “solde prévisionnel jour par jour < 10 s”.

## 2. Points validés
- Public mono-utilisateur uniquement : pas d’exposition multi-comptes multi-utilisateurs dans ce contrat.
- Pivot comptable unique : `booking_date` est retenu comme date pivot du calcul de solde prévisionnel.
- Montant canonique : `amount_cents: int` en centimes signés. C’est la norme partagée par `monopoly`, `enable-banking` et `gestio-core`.
- Statut de cycle de vie : `BOOKED` pour tout flux PDF, `BOOKED` / `PENDING` pour l’API.
- Identifiants PDF : empreinte SHA-256 déterministe conservée, car le PDF n’a pas d’identifiant natif.
- Traçabilité source : `SourceMetadata` obligatoire pour chaque transaction.
- Réconciliation bornée : stratégie à 3 niveaux validée sur la fenêtre mensuelle (~30-50 transactions).

## 3. Décisions de cadrage
1. **Normalisation exclusive en centimes**
   `gestio-core` consomme exclusivement `amount_cents`. Les parseurs `monopoly` doivent convertir leurs montants vers ce format avant émission.

2. **Propriétés décimales en lecture seule**
   `amount` et `balance_after` sont des propriétés dérivées, jamais stockées en base.

3. **Compatibilité contrats existants**
   Le contrat valide ne remet pas en cause `RawTransaction` et `Transaction` existants dans `monopoly`, mais ceux-ci sont considérés comme des représentations internes de parsing. La sortie publique du projet `monopoly` doit migrer vers `NormalizedTransaction`.

4. **Champ normalisé vs brut**
   `raw_description` est obligatoire. `clean_description` est facultatif mais recommandé pour le fingerprint et le rapprochement.

5. **Référence externe**
   `external_reference` est renseigné quand la source fournit une référence stable (`entry_reference`, UUID virement). Sinon `None`.

6. **Rejet de variantes de stockage flottant**
   Aucun contrat alternatif en `float` / `Decimal(12,2)` stocké n’est autorisé en sortie normalisée.

## 4. Frontières maintenues
- IN `monopoly` : parsing PDF, extraction, normalisation vers `NormalizedTransaction`, fingerprint PDF.
- OUT `monopoly` : calcul métier, UI, projections, authentification bancaire.
- Dépendances : `gestio-core` consomme ce contrat ; `enable-banking` alimente ce contrat ; la réconciliation reste dans `gestio-core`.

## 5. Points non résolus clos
- champs exploitables PDF : clos, validés par la recherche AGY.
- champs disponibles via API bancaire : clos, validés par la recherche AGY.
- schéma de référence transactions : clos, le contrat Pydantic défini dans `docs/RESEARCH_TRANSACTION_CONTRACT.md` fait référence.

## 6. Prochaine action
Passe le contrat validé à Claude pour :
- PRD de migration vers `NormalizedTransaction`
- graphe de tâches d’adoption par `monopoly` et `enable-banking`
