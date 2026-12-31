FROM php:8.3-cli

# phpcs, fetched at BUILD time at a pinned release; the lint container has no
# network when it runs.
RUN curl -fsSL -o /usr/local/bin/phpcs.phar \
    https://github.com/PHPCSStandards/PHP_CodeSniffer/releases/download/3.13.5/phpcs.phar \
    && echo "9ff3ddf1fcc6c9347a57bed63da10edfc6610e4339c6bee149e92537609c7939  /usr/local/bin/phpcs.phar" | sha256sum -c - \
    && php /usr/local/bin/phpcs.phar --version

COPY lint-php.sh /usr/local/bin/lint-php
RUN chmod +x /usr/local/bin/lint-php

WORKDIR /workspace
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lint-php"]
