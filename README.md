# POC IA

## 📋 Vue d'ensemble

**POC IA** est un fork (largement modifié) de Project-Livewire de Google.
C'est une petite application web interactive de conversation multimodale en temps réel avec l'intelligence artificielle. L'application permet aux utilisateurs d'interagir avec des modèles d'IA avancés (Gemini, OpenAI) via **texte, audio et vidéo** dans une interface web moderne et responsive.

### 🌟 Fonctionnalités principales

- **💬 Chat multimodal** : Interaction par texte, audio et vidéo
- **🎤 Reconnaissance vocale** : Transcription automatique de la parole en texte
- **🔊 Synthèse vocale** : Réponses audio en temps réel ou streamées
- **🌊 Streaming en temps réel** : Réponses progressives pour une expérience fluide
- **🛡️ Model Armor** : Filtrage et sécurité du contenu avec Google Model Armor
- **📱 Interface responsive** : Compatible desktop et mobile
- **🔧 Architecture modulaire** : Serveur WebSocket et client web séparés

## 🏗️ Architecture

```
poc-ia/
├── client/                    # Interface utilisateur web
│   ├── index.html            # Interface desktop
│   ├── mobile.html           # Interface mobile optimisée
│   ├── src/
│   │   ├── api/              # Communication WebSocket
│   │   ├── audio/            # Gestion audio (enregistrement, streaming)
│   │   ├── media/            # Gestion vidéo et webcam
│   │   └── utils/            # Utilitaires
│   ├── styles/               # Feuilles de style CSS
│   └── assets/               # Images et ressources statiques
│
├── server/                   # Serveur backend Python
│   ├── core/                 # Logique métier principale
│   │   ├── client_manager.py      # Gestionnaire des clients IA
│   │   ├── gemini_client.py       # Client Google Gemini
│   │   ├── langchain_client.py    # Client LangChain abstrait
│   │   ├── openai_client.py       # Client OpenAI
│   │   ├── session.py             # Gestion des sessions
│   │   ├── websocket_handler.py   # Gestionnaire WebSocket
│   │   ├── speech_services.py     # Services STT/TTS
│   │   ├── model_armor.py         # Sécurité du contenu
│   │   └── tools.py              # Outils et fonctions
│   ├── config/
│   │   ├── config.py              # Configuration système
│   │   └── system-instructions.txt # Instructions IA
│   ├── server.py             # Point d'entrée principal
│   └── requirements.txt      # Dépendances Python
│
└── test_*.py                 # Scripts de test
```

### 🔄 Flux de données

1. **Client** → WebSocket → **Serveur**
2. **Serveur** → Traitement (STT, Model Armor) → **IA Client**
3. **IA Client** → Réponse → **Serveur** → Traitement (TTS) → **Client**

## 🚀 Installation et configuration

### Prérequis

- **Python 3.11+**
- **Clés API** :
  - Google Gemini API ou Google Cloud (Vertex AI)
  - OpenAI API (optionnel)
  - Brave Search API (pour les outils de recherche)

### 🔧 Configuration du serveur

1. **Cloner le projet** :
```bash
git clone <repository-url>
cd poc-ia
```

2. **Installer les dépendances Python** :
```bash
cd server
pip install -r requirements.txt
```

3. **Configuration environnement** :
Créer un fichier `.env` dans le dossier `server/` :
```env
# Type de client IA (gemini ou openai)
AI_CLIENT_TYPE=gemini

# Configuration Gemini
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.0-flash-exp

# Configuration OpenAI (optionnel)
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4o

# Configuration Vertex AI (optionnel)
USE_VERTEX=false
GCP_PROJECT_ID=your_project_id
GCP_LOCATION=us-central1

# Fonctionnalités
STREAMING_ENABLED=true
MODEL_ARMOR_ENABLED=false
TOOL_ENABLED=false

# Model Armor (si activé)
MODEL_ARMOR_LOCATION=us-central1
MODEL_ARMOR_TEMPLATE_ID=your_template_id

# Outils (si activés)
BRAVE_SEARCH_API_KEY=your_brave_api_key

# Instructions personnalisées (optionnel)
INSTRUCTIONS_FILE=config/system-instructions.txt

# Logging
LOG_LEVEL=INFO
```

### 🌐 Configuration du client

1. **Naviguer vers le dossier client** :
```bash
cd ../client
```

2. **Configurer l'endpoint WebSocket** :
Modifier dans `index.html` et `mobile.html` :
```javascript
const wsEndpoint = 'ws://localhost:8081';  // Pour développement local
// ou
const wsEndpoint = 'wss://your-server-url'; // Pour production
```

## 🏃‍♂️ Utilisation

### Développement local

1. **Démarrer le serveur** :
```bash
cd server
python server.py
```
Le serveur démarre sur `ws://localhost:8081`

2. **Ouvrir le client** :
- Ouvrir `client/index.html` dans un navigateur pour la version desktop
- Ouvrir `client/mobile.html` pour la version mobile

## 🎮 Guide d'utilisation

### Interface utilisateur

#### 🖥️ Mode Desktop
- **Zone de chat** : Affichage des conversations avec support Markdown
- **Entrée texte** : Saisie de messages textuels
- **Bouton micro** : Enregistrement audio (maintenir appuyé)
- **Options** :
  - ✅ **Audio Response** : Activer les réponses vocales
  - 🌊 **Streaming** : Réponses en temps réel (défaut)
  - 🛡️ **Model Armor** : Filtrage de sécurité (incompatible avec streaming)
- **Reset** : Réinitialiser la conversation

#### 📱 Mode Mobile
- Interface optimisée pour écrans tactiles
- Boutons plus grands et navigation simplifiée
- Support de la caméra avant/arrière
- Partage d'écran disponible

### 🔊 Fonctionnalités audio

- **Enregistrement** : Cliquer et maintenir le bouton micro
- **Transcription** : Conversion automatique parole → texte
- **Synthèse vocale** : Réponses audio automatiques
- **Streaming audio** : Lecture en temps réel pour une latence réduite

### 🛡️ Modes de sécurité

#### Streaming (défaut)
- Réponses progressives en temps réel
- Latence minimale
- Meilleure expérience utilisateur

#### Model Armor
- Filtrage avancé du contenu
- Sécurité renforcée
- Mode non-streaming (latence plus élevée)

> ⚠️ **Note** : Streaming et Model Armor sont mutuellement exclusifs

## 🔧 Configuration avancée

### Clients IA supportés

#### 1. Google Gemini
```env
AI_CLIENT_TYPE=gemini
GEMINI_API_KEY=your_key
GEMINI_MODEL=gemini-2.0-flash-exp
```

#### 2. OpenAI
```env
AI_CLIENT_TYPE=openai
OPENAI_API_KEY=your_key
OPENAI_MODEL=gpt-4o
```

#### 3. Azure OpenAI
```env
AI_CLIENT_TYPE=openai
OPENAI_API_KEY=your_key
AZURE_OPENAI_BASE_URL=https://your-resource.openai.azure.com
AZURE_OPENAI_API_VERSION=2024-02-01
OPENAI_MODEL=gpt-4o
```

#### 4. Google Vertex AI
```env
AI_CLIENT_TYPE=gemini
USE_VERTEX=true
GCP_PROJECT_ID=your_project
GCP_LOCATION=us-central1
GEMINI_MODEL=gemini-2.0-flash-exp
```

### 🛠️ Outils et fonctions

L'application supporte l'ajout d'outils personnalisés via LangChain :

```env
TOOL_ENABLED=true
BRAVE_SEARCH_API_KEY=your_key
```

Les outils disponibles incluent :
- **Recherche web** : Recherche d'informations en temps réel
- **Fonctions personnalisées** : Extensibilité via l'API LangChain

### 📝 Instructions système personnalisées

Modifier `server/config/system-instructions.txt` pour personnaliser le comportement de l'IA :

```text
Vous êtes un assistant IA spécialisé en...
Votre ton doit être...
Vous devez toujours...
```

## 🔍 API et intégrations

### WebSocket API

#### Messages client → serveur

```json
// Message texte
{
  "type": "text",
  "data": "Votre message",
  "enable_audio": true,
  "model_armor_enabled": false,
  "streaming_enabled": true
}

// Message audio (base64)
{
  "type": "audio",
  "data": "base64_audio_data",
  "enable_audio": true,
  "model_armor_enabled": false,
  "streaming_enabled": true
}

// Reset conversation
{
  "type": "reset"
}
```

#### Messages serveur → client

```json
// Réponse ready
{ "ready": true }

// Chunk de texte (streaming)
{
  "type": "text_chunk",
  "data": "partie de texte"
}

// Texte complet
{
  "type": "text_content",
  "data": "réponse complète"
}

// Audio chunk (streaming)
{
  "type": "audio_chunk",
  "data": "base64_audio_chunk"
}

// Audio complet
{
  "type": "audio",
  "data": "base64_audio_data"
}

// Transcription input
{
  "type": "input_transcription",
  "data": "texte transcrit"
}

// Contenu bloqué
{
  "type": "blocked_content",
  "data": {
    "content_type": "user_prompt",
    "message": "Raison du blocage",
    "triggered_filters": ["filter1", "filter2"]
  }
}

// Erreur
{
  "type": "error",
  "data": {
    "message": "Description erreur",
    "error_type": "type_erreur"
  }
}
```

## 🐛 Dépannage

### Problèmes courants

#### 1. Erreur de connexion WebSocket
- Vérifier que le serveur est démarré
- Contrôler l'URL WebSocket dans le client
- Vérifier les règles de firewall

#### 2. Erreur d'authentification API
- Vérifier les clés API dans `.env`
- Contrôler les permissions Google Cloud
- Vérifier les quotas API

#### 3. Problèmes audio
- Autoriser l'accès au microphone dans le navigateur
- Vérifier la compatibilité audio (Chrome/Firefox recommandés)
- Contrôler les paramètres audio du système

#### 4. Model Armor non fonctionnel
```env
MODEL_ARMOR_ENABLED=true
MODEL_ARMOR_LOCATION=us-central1
MODEL_ARMOR_TEMPLATE_ID=your_template_id
```

### 📊 Monitoring et logs

#### Logs serveur
```bash
# Activer debug
LOG_LEVEL=DEBUG

# Logs en temps réel
python server.py
```

#### Logs client
Ouvrir la console développeur du navigateur (F12)

### 🧪 Tests

```bash
# Test serveur basique
python test_gemini.py

# Test Model Armor
python test_model_armor.py

# Test OpenAI
python test_openai.py
```

## 🔒 Sécurité

### Bonnes pratiques

1. **Clés API** :
   - Utiliser Google Secret Manager en production
   - Ne jamais commiter les clés dans le code
   - Rotation régulière des clés

2. **Model Armor** :
   - Activer pour les environnements de production
   - Configurer des templates de filtrage adaptés
   - Monitorer les contenus bloqués

3. **Réseau** :
   - Utiliser HTTPS/WSS en production
   - Configurer CORS approprié
   - Limiter les connexions par IP

## 🚀 Optimisation des performances

### Streaming vs Non-streaming

| Mode | Latence | Sécurité | Expérience |
|------|---------|----------|------------|
| **Streaming** | 🟢 Faible | 🟡 Standard | 🟢 Excellent |
| **Model Armor** | 🟡 Moyenne | 🟢 Élevée | 🟡 Bon |

### Recommandations

- **Développement** : Streaming activé
- **Production publique** : Model Armor activé
- **Production interne** : Streaming avec monitoring

## 📚 Documentation technique

### Architecture des composants

#### Serveur (Python)
- **`websocket_handler.py`** : Gestionnaire principal WebSocket
- **`session.py`** : Gestion des sessions utilisateur
- **`client_manager.py`** : Gestionnaire singleton des clients IA
- **`speech_services.py`** : Services STT/TTS Google Cloud
- **`model_armor.py`** : Intégration Google Model Armor

#### Client (JavaScript)
- **`aimodel-api.js`** : API WebSocket principale
- **`audio-recorder.js`** : Enregistrement audio
- **`streaming-tts.js`** : Lecture audio streamée
- **`media-handler.js`** : Gestion vidéo/webcam

### Extensibilité

#### Ajouter un nouveau client IA
1. Créer une classe héritant de `LangChainClient`
2. Implémenter les méthodes abstraites
3. Ajouter la configuration dans `config.py`
4. Enregistrer dans `client_manager.py`

#### Ajouter des outils personnalisés
1. Configurer `TOOL_ENABLED=true`
2. Ajouter les outils LangChain dans `tools.py`
3. Configurer les API keys nécessaires

## 🤝 Contribution

### Guide de développement

1. **Fork** le projet
2. Créer une **branche feature** (`git checkout -b feature/nouvelle-fonctionnalité`)
3. **Commiter** les changements (`git commit -am 'Ajout nouvelle fonctionnalité'`)
4. **Push** la branche (`git push origin feature/nouvelle-fonctionnalité`)
5. Créer une **Pull Request**

### Standards de code

- **Python** : PEP 8, type hints, docstrings
- **JavaScript** : ES6+, JSDoc, modules ES
- **Tests** : Coverage > 80%
- **Logs** : Messages informatifs et debug appropriés

## 📄 Licence

Ce projet est sous licence Apache 2.0. Voir le fichier `LICENSE` pour plus de détails.

## 🙏 Remerciements

- **Google** pour les APIs Gemini et Cloud Services
- **OpenAI** pour l'API GPT
- **LangChain** pour le framework d'orchestration IA
- **OnePoint** pour le support et le branding

---

**Project Livewire** - Une expérience de conversation IA multimodale de nouvelle génération 🚀