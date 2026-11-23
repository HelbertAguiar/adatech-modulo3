FROM nginx:stable-alpine

COPY index.html /usr/share/nginx/html/index.html
COPY assets/styles.css /usr/share/nginx/html/assets/styles.css
COPY nginx/site.conf /etc/nginx/conf.d/default.conf
