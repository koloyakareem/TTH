---
title: "My Expense Report resulted in a Server-Side Request Forgery (SSRF) on Lyft"
source: "nahamsec"
date: 2020-05-29
url: "https://www.nahamsec.com/posts/my-expense-report-resulted-in-a-server-side-request-forgery-ssrf-on-lyft"
tags: [ssrf, nahamsec]
---

# My Expense Report resulted in a Server-Side Request Forgery (SSRF) on Lyft

URL: https://www.nahamsec.com/posts/my-expense-report-resulted-in-a-server-side-request-forgery-ssrf-on-lyft

During a trip to a conference, I discovered that the Lyft app allowed users to create expense reports by exporting business ride history as a PDF or CSV file. Being an active Lyft user, this was excellent news to me since it made my life easier by simplifying the tedious process of work travel expenses. But it also begged the question: “Can I hack this thing?” Turned out, the answer is yes, thanks to my collaboration with Cody Brocious (@ Daeken)
