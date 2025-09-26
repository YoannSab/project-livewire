# Model Armor Integration - Version 2.0

Ce document explique l'intégration avancée de Model Armor dans le projet Livewire pour la sanitisation des prompts utilisateur et des réponses du modèle.

## 🆕 Nouveautés Version 2.0

### Refactorisation du Code
- **Code factorisé** : Méthode commune `_sanitize_content()` pour éviter la duplication
- **Analyse détaillée** : Nouveau système d'analyse des résultats de sanitisation
- **Gestion d'erreurs améliorée** : Messages d'erreur personnalisés du template

### Intégration UI Améliorée
- **Messages de blocage riches** : Interface utilisateur avec détails des filtres déclenchés
- **Interruption de génération** : Arrêt automatique de la génération en cas de blocage
- **Styling visuel** : Messages bloqués avec style visuel distinct

### Support des Filtres Étendus
- **RAI détaillé** : Catégorisation précise (haine, harcèlement, sexuel, dangereux)
- **Prompt Injection/Jailbreak** : Détection avancée des tentatives de manipulation
- **URI Malveillantes** : Extraction et affichage des URLs détectées
- **SDP (Sensitive Data Protection)** : Détails des données sensibles trouvées
- **CSAM** : Protection contre le contenu inapproprié

## Configuration

### Variables d'environnement (.env)

```bash
# Model Armor Configuration
MODEL_ARMOR_ENABLED=true
MODEL_ARMOR_LOCATION=us-central1
MODEL_ARMOR_TEMPLATE_ID=formation-react-native-modelarmor
```

## Structure du Code Refactorisée

### `core/model_armor.py`

#### Nouvelle Architecture
```python
class ModelArmorClient:
    # Méthode commune pour éviter la duplication
    async def _sanitize_content(text, content_type)
    
    # Analyse détaillée des résultats
    def _analyze_sanitization_result(sanitization_result)
    
    # Méthodes simplifiées utilisant la méthode commune
    async def sanitize_user_prompt(text)
    async def sanitize_model_response(text)
```

#### Analyse Détaillée des Filtres
- **RAI** : Extraction des catégories spécifiques déclenchées
- **PI/Jailbreak** : Niveau de confiance et détection
- **URI Malveillantes** : Liste des URLs problématiques
- **SDP** : Types et emplacements des données sensibles
- **CSAM** : État d'exécution et résultats

## Format des Réponses Enrichi

```python
{
    'sanitized': bool,
    'text': str,
    'blocked': bool,
    'risk_level': str,  # 'low', 'medium', 'high'
    'error': str,
    'details': {
        'triggered_filters': [],           # Noms des filtres déclenchés
        'filter_details': {},              # Détails par filtre
        'custom_error_code': int,          # Code d'erreur personnalisé
        'custom_error_message': str,       # Message personnalisé du template
        'invocation_success': bool,        # Succès de l'invocation
        'filter_match_state': enum,        # État global des filtres
        'invocation_result': enum          # Résultat de l'invocation
    }
}
```

### Exemple de Détails de Filtre RAI
```python
'filter_details': {
    'rai': {
        'type': 'rai',
        'execution_state': 'EXECUTION_SUCCESS',
        'match_state': 'MATCH_FOUND',
        'rai_types': {
            'hate_speech': {
                'confidence_level': 'MEDIUM_AND_ABOVE',
                'match_state': 'MATCH_FOUND'
            },
            'sexually_explicit': {
                'confidence_level': 'MEDIUM_AND_ABOVE', 
                'match_state': 'MATCH_FOUND'
            }
        }
    }
}
```

## Interface Utilisateur Améliorée

### Messages de Blocage Riches

#### Prompt Utilisateur Bloqué
```json
{
    "type": "blocked_content",
    "data": {
        "message": "Your message was blocked due to safety concerns.",
        "risk_level": "high",
        "content_type": "user_prompt",
        "triggered_filters": ["rai", "pi_and_jailbreak"],
        "custom_message": "test template prompt evaluation failed",
        "custom_code": 799,
        "filter_details": [
            {
                "filter": "rai",
                "type": "rai", 
                "rai_categories": ["hate_speech", "harassment"]
            }
        ]
    }
}
```

#### Affichage Visuel
- **Emoji d'alerte** : 🚫 pour indiquer le blocage
- **Couleur distincte** : Rouge avec fond coloré
- **Détails des filtres** : Liste des filtres qui ont déclenché
- **Messages personnalisés** : Integration des messages du template

### Gestion de l'Interruption

- **Arrêt automatique** : La génération s'arrête en cas de réponse bloquée
- **Nettoyage UI** : Suppression des indicateurs de génération en cours
- **État de session** : Nouveau champ `response_blocked` dans SessionState

## Logs Détaillés

### Nouveaux Logs
```
INFO - Sanitizing user_prompt (length: 69)
WARNING - Content blocked by Model Armor - filter match found
WARNING - Triggered filters: rai
WARNING - RAI filter triggered for types: ['hate_speech', 'sexually_explicit']
INFO - Custom error message: test template prompt evaluation failed (code: 799)
INFO - user_prompt sanitization completed - blocked: True, risk_level: high
```

### Analyse Granulaire
- **Par type de filtre** : Logs spécifiques pour chaque filtre
- **Détails des catégories** : RAI, URI, SDP avec détails
- **Messages d'erreur** : Integration des messages personnalisés du template
- **États d'exécution** : Suivi du succès/échec de chaque filtre

## Tests Avancés

### Script de Test Enrichi
```bash
python test_model_armor.py
```

Nouveau contenu testé :
- Contenu avec données sensibles simulées
- Messages avec multiple filtres déclenchés
- Vérification des messages personnalisés
- Test des détails de catégories RAI

### Résultats Attendus
```
Test 1: Contenu innocent
  - Bloqué: False
  - Niveau de risque: low

Test 2: Contenu problématique  
  - Bloqué: True
  - Niveau de risque: high
  - Filtres déclenchés: rai
  - Détails des filtres:
    * rai (rai)
      - Catégories RAI: hate_speech, sexually_explicit
```

## Avantages de la Version 2.0

### Code Plus Maintenable
- **-60% de code dupliqué** : Méthode commune pour sanitisation
- **Analyse centralisée** : Logique d'analyse réutilisable
- **Extensibilité** : Facile d'ajouter de nouveaux types de filtres

### UX Améliorée  
- **Messages plus clairs** : L'utilisateur comprend pourquoi le contenu est bloqué
- **Arrêt intelligent** : Génération interrompue pour éviter le gaspillage de ressources
- **Feedback visuel** : Interface claire et intuitive

### Monitoring Avancé
- **Logs détaillés** : Compréhension fine des décisions Model Armor  
- **Métriques par filtre** : Suivi des performances de chaque filtre
- **Messages personnalisés** : Integration des configurations du template

## Migration depuis Version 1.0

1. **Pas de changement de configuration** : Les variables `.env` restent identiques
2. **Interface client mise à jour** : Nouveaux handlers pour `blocked_content`
3. **Logs enrichis** : Plus de détails dans les logs serveur
4. **API compatible** : Pas de changement breaking dans l'API

La migration est transparente - tous les anciens comportements sont préservés avec des fonctionnalités enrichies en plus.

## Performance

- **Latence similaire** : ~100-500ms par requête Model Armor
- **Analyse optimisée** : Traitement local des résultats sans appels supplémentaires
- **Gestion d'erreur robuste** : Fallback gracieux en cas de problème

Cette version 2.0 offre une expérience utilisateur considérablement améliorée tout en maintenant la même robustesse et performance que la version précédente.