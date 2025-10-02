# Dockerfile pour le serveur Python
FROM python:3.13-slim

# Définir le répertoire de travail
WORKDIR /app

# Copier les fichiers de requirements
COPY requirements.txt .

# Installer les dépendances Python
RUN pip install --no-cache-dir -r requirements.txt

# Copier tout le code du serveur
COPY . .

# Exposer le port 8081 (port du WebSocket)
EXPOSE 8081

# Variables d'environnement par défaut
ENV LOG_LEVEL=INFO

# Commande pour démarrer le serveur
CMD ["python", "server.py"]