# Dockerfile pour le client (frontend)
FROM nginx:alpine

# Copier les fichiers du client vers le répertoire nginx
COPY . /usr/share/nginx/html

# Copier la configuration nginx personnalisée
COPY nginx.conf /etc/nginx/nginx.conf

# Exposer le port 80
EXPOSE 80

# Nginx démarre automatiquement avec l'image