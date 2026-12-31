FROM php:8.3-fpm

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libpq-dev \
    libsqlite3-dev \
    libzip-dev \
    unzip \
    curl \
    libfcgi-bin \
    && rm -rf /var/lib/apt/lists/*

# Install PHP extensions for MySQL, PostgreSQL, and SQLite
RUN docker-php-ext-install \
    pdo \
    pdo_mysql \
    pdo_pgsql \
    pdo_sqlite \
    pgsql \
    mysqli \
    zip

# php-fpm-healthcheck, fetched at BUILD time at a pinned release. The
# grading container has no network, so nothing is fetched when it runs.
RUN curl -fsSL -o /usr/local/bin/php-fpm-healthcheck \
    https://raw.githubusercontent.com/renatomefi/php-fpm-healthcheck/v0.5.0/php-fpm-healthcheck \
    && echo "8a457d0c027feab1c0fc2aae62c30133ab18a116a802649a711953cf66b31b57  /usr/local/bin/php-fpm-healthcheck" | sha256sum -c - \
    && chmod +x /usr/local/bin/php-fpm-healthcheck

# Enable PHP-FPM status page for healthcheck
RUN echo "pm.status_path = /status" >> /usr/local/etc/php-fpm.d/zz-docker.conf

WORKDIR /var/www/html
