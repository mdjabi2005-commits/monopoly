## Cadrage projet : monopoly

Contexte : projet Hermès `gestio`.
Source de cadrage : handoff public → hermes_project.

### Public
- L'utilisateur lui-même, sur ses propres comptes personnels.
- Aucun partage de comptes dans ce cadrage.
- Si ouverture ultérieure à d'autres utilisateurs, chaque utilisateur dispose de ses propres comptes.
- Pour l'instant, on verrouille sur 'toi uniquement'.

### Problème
- L'historique long terme est enfermé dans des relevés PDF.
- Sans extraction structurée, il est impossible de construire une vision fiable des charges récurrentes ni de valider des scénarios.

### Core Feature concernée
- Calculer et afficher le solde prévisionnel jour par jour.
- Sans celle-ci, `gestio` n'a pas de sens pour son usage.

### Rôle du projet
`monopoly` fournit les endpoints et la logique d'extraction depuis relevés PDF pour reconstituer un historique long terme exploitable par `gestio-core`.

### Frontières
- IN : relevés PDF bancaires, parsing/extraction, dédoublonnage par rapport à l'instantané `enable-banking`.
- OUT : interface utilisateur, calculs métier, scénarios, projections.
- Dépendances :
  - `gestio-core` consomme l'historique normalisé produit ici.
  - `enable-banking` fournit l'instantané servant de référence au dédoublonnage.

### Résultat observable
- Historique long terme structuré et disponible dans `gestio-core`.
- Détection et suppression des doublons lors du prochain relevé PDF.

### Acquis du cycle
- Public / problème / core feature validés.
- Périmètre des 3 projets acté.
- Verrouillage sur usage personnel mono-utilisateur.
- Mesure de performance ciblée : affichage de la courbe en <10s.

### Points non résolus
- Aucun pour l'instant.
