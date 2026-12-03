---
title: "Testing PHP2Shell Across Apache and PHP-FPM"
source: "cobalt"
date: 2026-11-26
url: "https://www.cobalt.io/blog/testing-php2shell-across-apache-and-php-fpm"
tags: [security, cobalt]
---

# Testing PHP2Shell Across Apache and PHP-FPM

URL: https://www.cobalt.io/blog/testing-php2shell-across-apache-and-php-fpm

After PHP2Shell was announced, I wanted to see whether CVE-2026-109619 could lead to command execution over HTTP in a complete web stack. I also wanted to know whether one exploit could work across different vulnerable PHP builds without build-specific calibration. I tested three lab deployments: I tested PHP2Shell across three deployments:
