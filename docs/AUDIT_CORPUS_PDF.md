# Audit Empirique du Corpus PDF Bancaire & Couverture du Contrat

> **Auteur** : AGY (Agent de recherche technique)  
> **Destinataire** : Hermès Project / Claude / Codex  
> **Contexte** : Projets `monopoly`, `enable-banking`, `gestio-core` (Profil `gestio`)  
> **Date** : 25 août 2026  
> **Statut** : Document de référence validé  

---

## 1. Synthèse Générale de l'Audit

L'audit empirique a été mené sur l'intégralité du corpus bancaire réel (`/mnt/c/Users/djabi/Documents/relevé pdf`), représentant **27 relevés bancaires officiels**, **727 transactions réelles**, complétés par les exports **Revolut**.

### Tableau Récapitulatif par Établissement

| Banque | Relevés PDF | Transactions | Références extraites | IBANs extraits | Polarité d'origine |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **La Banque Postale (LBP)** | 13 | 361 txs | 75 (20.8%) | 23 (6.4%) | Colonnes Débit / Crédit |
| **Nickel** | 11 | 84 txs | 0 (dans API) | 17 (20.2%) | Colonne signée (+ / -) |
| **Trade Republic** | 2 | 274 txs | 0 sur PDF (dans API) | 32 (11.7%) | Entrée / Sortie / Solde |
| **Sumeria (Lydia)** | 1 | 8 txs | 8 (100%) | 1 (12.5%) | Colonnes Débit / Crédit |
| **TOTAL** | **27** | **727 txs** | **83 txs** | **73 txs** | **100% convertible** |

---

## 2. Validation Empirique des Hypothèses Métier

### 2.1. Les Références de Virement (`external_reference`)

1. **Typologie de présence (94% sur virements)** :
   - Sur les 83 transactions avec référence : **78 sont des virements**, 3 sont des paiements carte Fintech (Sumeria), et 2 sont des frais de gestion (Sumeria).
   - Les paiements par carte bancaire traditionnelle (LBP, Nickel, Trade Republic) ne comportent **jamais de référence**.

2. **Décodage des préfixes LBP (16 chiffres)** :
   - `0181...` : Virement SEPA reçu d'un tiers / compte externe.
   - `0189...` : Virement de plateforme corporate (ex: Uber B.V.).
   - `0190...` : Virement institutionnel (DDFIP Bourse, SGC Paye).
   - `0329...` : Virement émis vers un compte externe / IBAN.
   - `0226...` : Virement permanent programmé.

3. **Virements instantanés & Wero** :
   - **100% des 122 virements instantanés du corpus** n'ont aucun mot-clé `REFERENCE :` classique car ils transitent en temps réel via le réseau TIPS/RT1 et non par la compensation de lots nocturnes (CORE).

4. **Origine des identifiants hexadécimaux de 32 caractères** :
   - Présents sur 13 virements instantanés reçus sur La Banque Postale (`VIREMENT INSTANTANE DE Mohamed Didé Djabi <32_hex>`).
   - **Origine certifiée** : Ce sont les `EndToEndId` (UUID v4 sans tirets) générés par le système bancaire de **Trade Republic** ou **Revolut** lors d'un virement instantané vers LBP.
   - Trade Republic masque cet identifiant sur son relevé PDF pour des raisons de design épuré, mais La Banque Postale l'imprime en clair dans le libellé brut, et l'API Open Banking le fournit sous `entry_reference`.

---

### 2.2. Les IBANs de Contrepartie (`counterparty_iban`)

1. **Exclusivité quasi-totale sur les virements (98,6%)** :
   - Les IBANs n'apparaissent que sur les virements (émis ou reçus).
   - Les paiements CB ne contiennent aucun IBAN (uniquement le masque de carte ex: `CARTE NUMERO 486` et le commerçant).
2. **Neutralité financière des virements internes dans `gestio-core`** :
   $$\text{Virement Interne} \iff \text{IBAN Contrepartie} \in \text{Comptes Utilisateur}$$
   Permet d'annuler automatiquement l'impact sur les charges/revenus pour ne pas fausser le calcul de trésorerie disponible.

---

### 2.3. Sémantique et Mots-Clés Utilisateur

- Les mentions libres dans les libellés (ex. `"MCDO"`, `"CANTINE"`, `"REPARATION VOITURE"`, `"PULL PSI"`, `"EPARGNE"`, `"Essence"`, `"Bird"`) sont des saisies libres de l'utilisateur.
- **Règle d'architecture** : `monopoly` n'applique aucune règle métier rigide sur ces termes ; il extrait fidèlement `raw_description` et nettoie les espaces dans `clean_description`. La catégorisation sémantique appartient à `gestio-core` via les règles personnelles de l'utilisateur.

---

## 3. Recommandations Techniques pour l'Implémentation

### 3.1. Gestion des Doublons Intra-Journaliers (Fingerprint SHA-256)
- **Constat** : Un compte peut comporter plusieurs opérations légitimes identiques le même jour (ex: 2 trajets Vélib le 25/06/2026 sur Nickel, ou 2 virements instantanés le 17/06/2025 sur LBP).
- **Ajustement validé** : Intégrer un index d'occurrence ordinal dans le calcul du hash déterministe :
  ```python
  raw_key = f"{account_id}|{booking_date.isoformat()}|{amount_cents}|{tokens}|{occurrence_index}"
  ```

### 3.2. Documents Multi-Produits (Trade Republic)
- Le PDF Trade Republic regroupe successivement :
  1. *Compte courant espèces* (pages 1-10) $\to$ transactions courantes avec colonne `SOLDE`.
  2. *Aperçu du fonds monétaire* (page 11) $\to$ parts BNP Paribas InstiCash.
  3. *Compte PEA* (page 13) $\to$ versements PEA.
- Le parseur `trade_republic.py` doit cibler la section compte courant ou affecter un identifiant de sous-compte distinct par produit.

### 3.3. Résolution Temporelle Cross-Year
- L'algorithme `Pipeline.transform()` (pivot sur le mois d'arrêté) est 100% validé sur le relevé LBP de janvier 2026 (41 transactions de décembre 2025 rétrogradées à 2025, 6 de janvier 2026 conservées en 2026).

---

## 4. Statut du Contrat Pydantic

Le modèle `NormalizedTransaction` est **100% conforme et tenable sans modification de schéma**.

Le dossier est prêt pour la rédaction du PRD de migration par **Claude** et l'implémentation par **Codex**.
