# Recherche Technique : Champs PDF vs API & Contrat Pydantic Commun

> **Auteur** : AGY (Agent de recherche technique)  
> **Destinataire** : Hermès Project  
> **Contexte** : Projets `monopoly`, `enable-banking`, `gestio-core` (Profil `gestio`)  
> **Date** : 25 août 2026  
> **Statut** : Livrable de recherche  

---

## 1. Contexte & Problématique

Dans l'écosystème **Gestio**, la Core Feature consiste à **calculer et afficher le solde prévisionnel jour par jour** en moins de 10 secondes. Pour alimenter ce calcul avec un historique fiable sans saisie manuelle, le système s'appuie sur deux sources d'acquisition complémentaires :
1. **L'API Bancaire (`enable-banking`)** : acquisition automatisée et quasi temps réel sur une fenêtre glissante courte (~90 jours), incluant les opérations en cours (`PENDING`) et finalisées (`BOOKED`).
2. **Les Relevés PDF (`monopoly`)** : acquisition de l'historique long terme (plusieurs mois / années) et vérité légale mensuelle.

### Le défi
Ces deux sources présentent des représentations hétérogènes :
- Le PDF fournit des lignes textuelles concaténées, sans identifiant unique pérenne, avec des formats de montants et de dates propres à chaque banque.
- L'API Open Banking fournit un flux JSON structuré basé sur ISO 20022 / Berlin Group, avec des montants absolus non signés et des indicateurs `CRDT`/`DBIT`, ainsi que des dates distinctes (`booking_date` vs `transaction_date`).

Pour permettre à `gestio-core` de fusionner ces données sans collision ni doublon lors de la parution mensuelle du relevé officiel, un **contrat Pydantic unique de normalisation** et un **algorithme de dédoublonnage/réconciliation** sont indispensables.

---

## 2. Analyse Empirique : Champs Réellement Disponibles

### 2.1. Données issues des Relevés PDF (`monopoly`)

L'analyse du corpus Monopoly (26 banques implémentées, dont *La Banque Postale*, *Nickel*, *Sumeria*, *Trade Republic*, *Chase*, *Amex*, *BofA*, etc.) met en évidence les champs observables :

| Catégorie | Champ Observable | Format / Variations constatées | Fiabilité / Remarques |
| :--- | :--- | :--- | :--- |
| **En-tête Document** | `statement_date` | Date arrêtée (ex. `09 juillet 2026`, `31/07/2026`) | **Crucial** : Permet de déterminer l'année des transactions lorsque le tableau ne contient que `JJ/MM`. |
| | `account_id` / IBAN | Masqué ou complet (ex. `Compte N° 0486...`, `FR76...`) | Permet d'isoler le compte d'imputation. |
| | `initial_balance` / `final_balance` | Montant signé ou Débit/Crédit | Utilisé pour le contrôle de cohérence comptable (*safety check*). |
| **Ligne Transaction** | `date` | `JJ/MM`, `JJ/MM/AAAA`, `DD MMM` (ex. `01 sept.`) | Nécessite un algorithme de résolution d'année avec prise en compte du passage d'année (*cross-year* Déc/Jan). |
| | `raw_description` | Chaîne brute, souvent multiligne | Contient le type d'opération (`ACHAT CB`, `VIR SEPA`, `PRLV`), le commerçant, la ville/pays, le masque de carte, la référence. |
| | `amount` | Format français (`1 234,56`) ou anglo-saxon (`1,234.56`) | Nécessite un nettoyage des espaces insécables (`\xa0`, `\u202f`), virgules et apostrophes. |
| | `polarity` (Signe) | - 2 colonnes Débit / Crédit<br>- 1 colonne avec `-` / `+`<br>- Suffixe `CR` / `DR`<br>- Parenthèses `(12.34)` | Doit être normalisé selon la convention comptable universelle (- pour débit, + pour crédit). |
| | `running_balance` | Montant optionnel | Disponible chez certaines banques (*Trade Republic*, *Sumeria*, *Chase*), absent chez d'autres (*LBP*, *Nickel*). |
| **Limites PDF** | `id` universel | **Absent** | Aucun UUID natif. Nécessite une empreinte déterministe (Fingerprint SHA-256). |
| | `status` | **Implicite** | Toujours `BOOKED` (un PDF mensuel ne contient jamais d'autorisations temporaires). |

---

### 2.2. Données issues de l'API Open Banking (`enable-banking`)

D'après la spécification OpenAPI 3.1 `Enable Banking Accounts Data API` et les normes PSD2 / Berlin Group NextGenPSD2 / ISO 20022 :

| Champ API | Type | Présence | Description & Usage |
| :--- | :--- | :--- | :--- |
| `entry_reference` | `string` | Recommandé / Fréquent | **Identifiant pérenne** fourni par l'ASPSP (banque). Clé recommandée pour le suivi inter-sessions. |
| `transaction_id` | `string` | Variable | Identifiant technique de session. Peut varier d'un appel à l'autre selon l'ASPSP. |
| `booking_date` | `string (date)` | Obligatoire si `BOOK` | Date de comptabilisation effective sur le compte (`YYYY-MM-DD`). |
| `value_date` | `string (date)` | Optionnel | Date de valeur financière. |
| `transaction_date` | `string (date/datetime)` | Optionnel | Date/heure réelle à laquelle l'utilisateur a initié l'acte d'achat ou le virement. |
| `transaction_amount.amount` | `string` | Obligatoire | Valeur monétaire absolue (ex. `"4.64"`). |
| `transaction_amount.currency` | `string` | Obligatoire | Code ISO 4217 (ex. `"EUR"`). |
| `credit_debit_indicator` | `enum ("CRDT", "DBIT")`| Obligatoire | Sens du flux : `CRDT` = Entrée (+), `DBIT` = Sortie (-). |
| `status` | `enum ("BOOK", "PDNG")` | Obligatoire | `BOOK` = Comptabilisé / Finalisé, `PDNG` = En cours d'autorisation / En attente. |
| `remittance_information` | `list[str]` | Fréquent | Libellés bruts, motifs de virement, références de paiement. |
| `creditor_name` / `debtor_name` | `string` | Optionnel | Nom du tiers (bénéficiaire pour un débit, émetteur pour un crédit). |
| `creditor_account` / `debtor_account` | `object` (`iban`, etc.) | Optionnel | Coordonnées bancaires de la contrepartie. |
| `bank_transaction_code` | `object` | Optionnel | Code standardisé ISO 20022 (Domain, Family, SubFamily e.g. `PMNT-RCDD`). |
| `proprietary_bank_transaction_code` | `string` | Optionnel | Code interne banque (ex. `VIR`, `CB`, `PREL`). |
| `balance_after_transaction` | `object` | Optionnel | Solde après imputation de la transaction. |

---

## 3. Pratiques Courantes de Normalisation & Standards

### 3.1. Standards Interopérables et Formats de Référence
1. **ISO 20022 (CAMT.053 / CAMT.054)** : Standard universel bancaire pour les relevés et avis d'opérations. Structure la séparation entre montant absolu, indicateur `CdtDbtInd`, dates (`BookgDt`, `ValDt`) et références (`NtryRef`).
2. **Berlin Group NextGenPSD2** : Standard européen pour l'accès aux comptes (Open Banking). Reprend la terminologie ISO 20022.
3. **OFX (Open Financial Exchange)** : Standard d'exportation pour logiciels de gestion. Utilise un montant signé `TRNAMT` (- pour débit, + pour crédit) et `DTPOSTED`.
4. **Applications Modernes (Firefly III, Actual Budget, Lunch Money, Plaid)** :
   - Utilisation de montants signés pour simplifier les sommes arithmétiques.
   - Stockage des montants sous forme d'entiers en centimes (`amount_cents: int`) pour éliminer tout risque d'imprécision lié aux flottants IEEE 754.
   - Distinction formelle entre `cleared` / `booked` et `pending`.

### 3.2. Règles de Normalisation Retenues

1. **Montant et Signe (Convention Universelle)** :
   - Tout débit / dépense / sortie d'argent est **négatif** (`amount < 0`).
   - Tout crédit / recette / entrée d'argent est **positif** (`amount > 0`).
   - Stockage en centimes entiers (`amount_cents: int`) et/ou `Decimal(12, 2)`.
2. **Gestion des Deux Dates (Date Drift)** :
   - `booking_date` (Date comptable / pivot) : la date officielle à laquelle le solde bancaire est impacté. **C'est la date pivot pour le calcul du solde prévisionnel**.
   - `transaction_date` (Date d'opération) : date réelle du paiement par carte ou de l'initiation du virement. Utile pour l'affichage UX et la réconciliation.
3. **Libellés (Raw vs Clean)** :
   - `raw_description` : conservation stricte du texte brut d'origine (garantie d'auditabilité).
   - `clean_description` : libellé épuré des espaces superflus, des identifiants techniques et des préfixes banques récurrents (`ACHAT CB`, `CARTE NUMERO`, etc.).
4. **Empreinte de Dédoublonnage (Fingerprinting)** :
   - Pour chaque transaction (PDF ou API), calcul d'un hash déterministe SHA-256 basé sur `(account_id, booking_date, amount_cents, normalized_tokens)`.

---

## 4. Stratégie de Réconciliation Bornée (PDF 📄 vs API ⚡)

Comme formalisé dans la décision d'architecture Gestio (`docs/RECONCILIATION_DECISION.md`) :
- **La réconciliation s'opère sur un sous-ensemble borné** : le mois écoulé représente environ 30 à 50 transactions par compte.
- **Cycle de vie** :
  1. *Temps réel* : Les transactions arrivent via l'API Enable Banking (statuts `PENDING` puis `BOOKED`).
  2. *Bilan mensuel (le 8 du mois)* : L'utilisateur importe son relevé officiel PDF.
  3. *Fusion / Dédoublonnage* :
     - Les transactions `PENDING` obsolètes de l'API sont purgées.
     - Les transactions `BOOKED` de l'API sont associées aux lignes du PDF via le **filtre mathématique à 3 niveaux** :
       - **Niveau 1** : `accountId` identique + `amount_cents` identique au centime près + écart de date $\le 1$ jour.
       - **Niveau 2** : En cas d'égalités multiples le même jour (ex. 2 achats à 2,50 €), appariement FIFO + similarité Jaccard sur les mots-clés du commerçant (`LECLERC`, `UBER`).
       - **Niveau 3** : Rapprochement immédiat $O(1)$ si un identifiant technique ou une référence de virement est partagée.

---

## 5. Spécification du Contrat Pydantic Commun

Voici le modèle de données Pydantic v2 recommandé pour `monopoly`, `enable-banking` et `gestio-core` :

```python
from datetime import date as DateType
from decimal import Decimal
from enum import StrEnum
import hashlib
import re
from typing import Any
from pydantic import BaseModel, Field, field_validator, model_validator


class TransactionStatus(StrEnum):
    """Statut de la transaction dans le cycle de vie bancaire."""
    BOOKED = "BOOKED"    # Comptabilisé / Finalisé (défaut PDF)
    PENDING = "PENDING"  # En cours d'autorisation / En attente (API uniquement)


class TransactionSourceType(StrEnum):
    """Origine de l'acquisition de la transaction."""
    PDF = "PDF"
    API = "API"
    MANUAL = "MANUAL"


class SourceMetadata(BaseModel):
    """Traçabilité de la source de données."""
    source_type: TransactionSourceType
    provider: str = Field(description="Nom de la banque ou du fournisseur (ex: 'nickel', 'enable_banking')")
    file_name: str | None = Field(default=None, description="Nom du fichier PDF source")
    page_number: int | None = Field(default=None, description="Numéro de page dans le PDF")
    raw_payload: dict[str, Any] | None = Field(default=None, description="Payload brut d'origine si API")


class NormalizedTransaction(BaseModel):
    """
    Contrat Pydantic unique de transaction normalisée pour Gestio.
    
    Interopérable entre Monopoly (PDF) et Enable Banking (API).
    """
    # Identifiants
    id: str = Field(
        description="Identifiant unique ou hash déterministe (SHA-256) de la transaction"
    )
    account_id: str = Field(
        description="Identifiant normalisé du compte ou IBAN (ex: 'FR76...')"
    )
    external_reference: str | None = Field(
        default=None, 
        description="Référence externe stable (entry_reference ASPSP, numéro de virement, UUID)"
    )

    # Dates
    booking_date: DateType = Field(
        description="Date de comptabilisation effective (date pivot pour le calcul du solde prévisionnel)"
    )
    transaction_date: DateType | None = Field(
        default=None, 
        description="Date réelle de l'acte d'achat ou de l'opération (si disponible)"
    )

    # Montant & Solde
    amount_cents: int = Field(
        description="Montant en centimes entiers signé (- = débit/dépense, + = crédit/recette)"
    )
    currency: str = Field(
        default="EUR", 
        description="Code devise ISO 4217 (ex: 'EUR')"
    )
    balance_after_cents: int | None = Field(
        default=None, 
        description="Solde du compte après l'opération en centimes entiers (si disponible)"
    )

    # Libellés & Tiers
    raw_description: str = Field(
        description="Libellé complet non altéré extrait du document ou de l'API"
    )
    clean_description: str = Field(
        description="Libellé normalisé (espaces compactés, majuscules, préfixes techniques nettoyés)"
    )
    counterparty_name: str | None = Field(
        default=None, 
        description="Nom du bénéficiaire ou de l'émetteur extrait"
    )
    counterparty_iban: str | None = Field(
        default=None, 
        description="IBAN de la contrepartie si présent (détection virements internes)"
    )

    # Catégorisation & Métadonnées
    status: TransactionStatus = Field(
        default=TransactionStatus.BOOKED, 
        description="Statut de l'écriture (BOOKED ou PENDING)"
    )
    source: SourceMetadata = Field(
        description="Métadonnées sur l'origine de l'extraction"
    )
    reconciliation_id: str | None = Field(
        default=None, 
        description="Identifiant de liaison entre l'entrée API et l'entrée PDF correspondante"
    )

    @property
    def amount(self) -> Decimal:
        """Montant signé sous forme décimale standard."""
        return Decimal(self.amount_cents) / Decimal(100)

    @property
    def balance_after(self) -> Decimal | None:
        """Solde après opération sous forme décimale standard."""
        if self.balance_after_cents is None:
            return None
        return Decimal(self.balance_after_cents) / Decimal(100)

    @classmethod
    def compute_fingerprint(
        cls,
        account_id: str,
        booking_date: DateType,
        amount_cents: int,
        clean_description: str,
    ) -> str:
        """Calcule un hash SHA-256 déterministe pour dédoublonner une transaction."""
        # Normalisation des tokens pour résister aux petites variations d'espaces
        tokens = " ".join(sorted(re.findall(r"\w+", clean_description.upper())))
        raw_key = f"{account_id}|{booking_date.isoformat()}|{amount_cents}|{tokens}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
```

---

## 6. Règles de Mapping Formelles

> [!IMPORTANT]
> **Superseded par DEC-004-identite-de-compte, le 2026-08-30.**
> Les deux mappings ci-dessous envoient l'IBAN directement vers `account_id`. La
> décision retient un identifiant interne à `gestio-core` vers lequel l'IBAN et
> `identification_hash` **résolvent**, plutôt que d'être eux-mêmes `account_id`.
> Motif : les comptes sans IBAN dédié — Livret A, LDDS — ne sont couverts par aucune
> des deux clés, or l'épargne actuelle est la variable 1 du modèle et se lit
> précisément sur ceux-là.
> Ce document n'est pas réécrit : il enregistre ce qui a été trouvé à sa date. Voir
> `gestio-core/docs/RESEARCH_IDENTITE_DE_COMPTE.md` et la décision.

### 6.1. Mapping depuis Monopoly (Relevé PDF)

```
┌───────────────────────────────────────────────────────────┐
│                    Monopoly (PDF)                         │
├────────────────────────────────┬──────────────────────────┤
│ Champ Extrait                  │ NormalizedTransaction    │
├────────────────────────────────┼──────────────────────────┤
│ account_iban / bank_name       │ account_id               │
│ date (converti ISO + an)       │ booking_date             │
│ (si date achat explicite)      │ transaction_date         │
│ amount (converti en centimes   │ amount_cents (signé)     │
│   avec auto_polarity / colonnes│                          │
│ description (brut)             │ raw_description          │
│ description (nettoyé)          │ clean_description        │
│ balance (si présent)           │ balance_after_cents      │
│ (toujours BOOKED)              │ status = BOOKED          │
│ SourceMetadata(PDF, ...)       │ source                   │
│ compute_fingerprint(...)       │ id                       │
└────────────────────────────────┴──────────────────────────┘
```

### 6.2. Mapping depuis Enable Banking (API)

```
┌───────────────────────────────────────────────────────────┐
│                 Enable Banking (API)                      │
├────────────────────────────────┬──────────────────────────┤
│ Champ API                      │ NormalizedTransaction    │
├────────────────────────────────┼──────────────────────────┤
│ account_id / iban              │ account_id               │
│ entry_reference                │ external_reference       │
│ booking_date                   │ booking_date             │
│ transaction_date / value_date  │ transaction_date         │
│ transaction_amount.amount      │ amount_cents             │
│   * (-1 si DBIT, +1 si CRDT)   │                          │
│ remittance_information[0]      │ raw_description          │
│ creditor_name / debtor_name    │ counterparty_name        │
│ status ("BOOK" / "PDNG")       │ status (BOOKED / PENDING)│
│ balance_after_transaction      │ balance_after_cents      │
│ SourceMetadata(API, ...)       │ source                   │
│ entry_reference or fingerprint │ id                       │
└────────────────────────────────┴──────────────────────────┘
```

---

## 7. Synthèse et Recommandations pour l'Équipe

1. **Adoption du modèle en centimes entiers (`int`)** : Élimine les anomalies de calcul de solde dues aux arrondis flottants.
2. **Pivot sur `booking_date`** : Assure que le calcul du solde prévisionnel jour par jour s'aligne exactement sur les dates d'imputation bancaire.
3. **Consolidation mensuelle** : La parution du relevé PDF mensuel remplace définitivement les transactions API du mois écoulé par la version certifiée PDF, tout en conservant les métadonnées de réconciliation.
