---
title: "How To Review Code For Vulnerabilities"
source: "vickieli"
date: 2021-11-04
url: "https://vickieli.dev/development/code-review-intro/"
tags: [rce, vickieli]
---

# How To Review Code For Vulnerabilities

URL: https://vickieli.dev/development/code-review-intro/

Performing a source code review is one of the best ways to find security issues in an application. But how do you do it? In this tutorial, I will go through some tactics for performing a security code review on your application. Prerequisites Before you start reviewing code, learn what the most common vulnerabilities are for the target application type. Getting familiar with the indicators and signatures of those vulnerabilities will help you identify similar patterns in source code. For example, the signature for an XXE vulnerability is passing user-supplied XML to a parser without disabling DTDs or external entities. (More about XXEs here .) Although vulnerabilities have common patterns in code, these patterns can look quite different in different contexts. Knowing the programming langua
