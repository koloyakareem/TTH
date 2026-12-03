---
title: "VirtualBox Process Hardening on Windows 2026 Edition: What’s a Single Bit Between Friends?"
source: "projectzero"
date: 2026-11-23
url: "https://projectzero.google/2026/11/virtualbox-process-hardening.html"
tags: [access_control, projectzero]
---

# VirtualBox Process Hardening on Windows 2026 Edition: What’s a Single Bit Between Friends?

URL: https://projectzero.google/2026/11/virtualbox-process-hardening.html

Back in 2017 I did some research into Oracle VirtualBox on Windows. Specifically I focussed on their mechanism to protect their VM processes from the user on the host. The protection was to gate who could open the kernel driver, which might allow for privilege escalation due to the way it was designed. At the time I found 3 ways of bypassing the protection, with an additional issue in COM’s runtime I reported in 2020. These issues were all written up in this post . Fast forward to 2026 and I decided to look at VirtualBox again to see if much had changed. This time I found 3 new bypasses for protected processes, with an additional bug which was a broken fix for the 2020 bypass breaking due to changes in Windows. In this blog post I want to focus on one specific issue CVE-2026-87268 which ab
